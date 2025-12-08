import uuid, aiofiles, os
import pandas as pd
import json
import asyncio
import shlex
import numpy as np
import re
from insight_generator import InsightGenerator
from datetime import datetime
import shutil
import asyncio.subprocess
import subprocess, pickle, sys, tempfile
from logger_module import log_action, handle_error


OLLAMA_MODEL = "llama2:latest"

async def save_uploaded_file(upload_file,dest_dir:str)->str:
    filename = f"{uuid.uuid4().hex}_{upload_file.filename}"
    path = os.path.join(dest_dir,filename)
    try:
        async with aiofiles.open(path,'wb') as out:
            content = await upload_file.read()
            await out.write(content)
        log_action(f"File uploaded and saved:{filename}",f"Save at{path}")
        return path
    except Exception as e:
        return handle_error(e,step="File Upload")

def preview_csv(file_path:str,n_rows:int = 5)->pd.DataFrame:
   try:
       df = pd.read_csv(file_path)
       return{
           "columns": df.columns.tolist(),
           "preview":df.head(n_rows).to_dict(orient = "records")
       }
   except Exception as e:
       return handle_error(e,step = "CSV Preview")
   
   

def build_cleaning_prompt(file_path: str, user_instructions: str, n_rows: int = 5) -> str:
    preview_data = preview_csv(file_path, n_rows)

    if "error" in preview_data:
        return f"error in reading data: {preview_data['error']}"
    prompt = f"""
    You are a **senior Python data engineer**.
    Generate **only valid, executable Python pandas code** to clean and transform a CSV DataFrame named `df`.

    STRICT RULES (Follow Exactly):
    1. Your entire output must be **pure Python code**.
    ❌ No explanations, comments, markdown, or text.
    ❌ Do NOT use ``` or ```python or markdown fences.
    ✅ Start immediately with Python code.

    2. Every parenthesis, bracket, and quote must be balanced — no syntax errors.
    3. Do NOT start or end with unmatched `)` `]` or `}}`.
    4. NEVER output partial code or add extra text before or after the code block.

    ---

    ### Data Cleaning Rules

    5. **Handle missing values properly:**
    ✅ Use:
        df['Age'].fillna(df['Age'].median(), inplace=True)
        df['City'].fillna("Unknown", inplace=True)
    ❌ Never use:
        df = df.fillna(...)
        df['col'] = df['col'].fillna(..., inplace=True)

    6. **Remove duplicates safely:**
    ✅ Use:
        df.drop_duplicates(inplace=True)
    ❌ Never use:
        df = df.drop_duplicates(inplace=True)

    7. **Convert date columns:**
    ✅ Use:
        df['SubscriptionDate'] = pd.to_datetime(df['SubscriptionDate'], errors='coerce')
    ❌ Never use:
        df = pd.to_datetime(df['SubscriptionDate'])

    8. **Drop rows with missing values:**
    ✅ Use:
        df.dropna(inplace=True)
    ❌ Never use:
        df = df.dropna(inplace=True)

    9. **Category cleanup (if applicable):**
    ✅ Use:
        df['Country'] = df['Country'].astype('category')
    ❌ Never use:
        df['Country'] = pd.Categorical(df['Country'])

    10. Use **exact column names** from the schema below — no renaming, no guessing.
    11. Assume `df` is already loaded — do NOT reload CSV or create new DataFrames.
    12. Do NOT define or assign to variables like `cleaned_df`, `temp_df`, `output_df`. Only use `df`.
    13. Do NOT include any print(), display(), return, or markdown output.
    14. Do NOT include any lines starting with '#' or text explanations.

    ---

    ### Final Output Block
    Always end with this exact block (do not modify or rename anything):

    cleaned_preview = df.head().to_dict(orient="records")
    insights = {{
        "columns": list(df.columns),
        "null_counts": df.isnull().sum().to_dict(),
        "row_count": len(df)
    }}
    integrity_report = {{
        "issues": []
    }}

    ---

    ### Context

    CSV Schema:
    {json.dumps(preview_data['columns'], indent=2)}

    Sample Data:
    {json.dumps(preview_data['preview'], indent=2)}

    User Instructions:
    {user_instructions}

    ---

    REMEMBER:
    - Output ONLY valid Python pandas code.
    - No markdown, no comments, no natural language.
    - Never reassign `df` using inplace operations.
    - Never output empty or partial responses.
    If you cannot comply, output **nothing**.
    """





    log_action("Prompt generated", f"Instructions: {user_instructions}, columns: {preview_data['columns']}")
    return prompt


async def call_llm(prompt:str) -> str:
    """send prompt to llma and retrun the code response"""
    cmd = cmd = f"ollama run {OLLAMA_MODEL} {shlex.quote(prompt)}"
        # Run the ollama cli command
    try:
        process = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout,stderr = await process.communicate()
        
        if process.returncode != 0:
            return handle_error(Exception(stderr.decode().strip()),step="LLM Call")
        log_action("LLM Called",f"Model: {OLLAMA_MODEL}, Prompt length: {len(prompt)} char, Response length: {len(stdout.decode().strip())} chars")
        return{"response":stdout.decode().strip()}
    except Exception as e:
        return handle_error(e,step = "LLM Call")


async def execute_cleaning_code(file_path:str,user_instructions:str)-> str:
    try:
        #1 build prompt
        prompt_build  = build_cleaning_prompt(file_path,user_instructions)
        
        #2 get the code from llm
        llm_result = await call_llm(prompt_build)
        if isinstance(llm_result, str):
            llm_result = {"response":llm_result}
        
        
        code = llm_result.get("response","")
        log_action("Code received from LLM",f"Code lines:{code}")
        code = code.replace("```","")
        # code = sanitize_llm_code(code)
        code = code.strip()
        #Detectinvalide llm code 
        # if not code or code.strip( ) in [")","]","}","(","[","{"]:
        #     log_action("Invalid code received from LLM",f"Code length:{len(code)}")
        #     code = await attempt_self_correction(code,file_path,[], "LLM returned invalid or empty code.")
            
        #attempt to fix unbalanced parentheses
        # if not is_balanced(code):
        #     log_action("Unbalanced code detected",f"Code length:{len(code)}")
        #     code = await attempt_self_correction(code,file_path,[], "Unbalanced parentheses or quotes detected.")
        # # code_lines = [line for line in code.splitlines() if not line.strip().startswith("#")]
        code =code.strip()
        log_action("Code sanitized",f"Code lines:{code}")
        log_action("Code received from LLM",f"Code lines:{len(code.splitlines())}")
        #after cleaning code here is fixed lines 
        
        #Load the csv into dataframe"
        df = pd.read_csv(file_path)
        valid_columns = df.columns.tolist()
        
        #code validation and fixing
        code = validate_and_fix_code(code,file_path,valid_columns)
        if not isinstance(code, str):
            code = str(code)
        log_action("code Validated",f"code lines:{len(code.splitlines())}")
        
        #Safe execution environment
        local_vars = {"pd":pd,"df":df,"np":np,"file_path": file_path}
        
        #saving the code to file for referance
        with open("last_generated_code.py","w") as debug_file:
            debug_file.write(code)
        log_action("Code saved for referance",f"at last_generated_code.py")
        
        #checking syntex errors before execution
        # try:
        #     compile(code,"<string>","exec")
        # except SyntaxError as se:
        #     log_action("Syntax error in generated code",f"{str(se)}")
        #     code = await attempt_self_correction(code,file_path,valid_columns, f"Syntax Error: {str(se)}")
        #     try:
        #         compile(code,"<string>","exec")
        #     except SyntaxError as se2:
        #         return handle_error(Exception(f"Syntax Error after correction: {str(se2)}"),step="Code Execution")
        #execute the code with self correction attempts
        # max_attempts = 2
        # for attempts in range(max_attempts):
        #     try:
        #         compile(code,"<string>","exec")
        #         exec(code,{},local_vars)
        #         log_action("Code executed",f"Attempt:{attempts+1} succeeded")
        #         break # Exit loop if execution is successful
        #     except Exception as exec_error:
        #         error_msg = str(exec_error)
        #         log_action("Code execution error",f"Attempt:{attempts+1}, Error:{error_msg}")
        #         if attempts < max_attempts - 1:
        #             code = await attempt_self_correction(code,file_path,valid_columns,error_msg)
        #         else:
        #             return handle_error(exec_error,step="Code Execution")
        # code = re.sub(r"[\)\]\}]+$", "", code)
        
        exec(code,{},local_vars)

        # clean_df = await run_in_executor_subprocess(df,code)
        # if isinstance(clean_df, dict) and "error" in clean_df:
        #     return clean_df
                
        #get the transformed dataframe 
        clean_df = local_vars["df"]
        log_action("code Executed",f"Transfrom Dataframe rows:{len(clean_df)}, columns:{clean_df.columns.tolist()}")
        
        #enforce date conversion on know date column
        # if "SubscriptionDate" in clean_df.columns:
        #     clean_df["SubscriptionDate"] = pd.to_datetime(clean_df["SubscriptionDate"],errors="coerce")
        for col in clean_df.columns:
            if"date" in col.lower():
                clean_df[col] = pd.to_datetime(clean_df[col],errors = "coerce")
                log_action("Date Converted",f"column:{col}")
        
        #text and catogorical cleaning 
        if "Name" in clean_df.columns:
            clean_df["Name"] = clean_df["Name"].astype(str).str.title().str.strip()
            log_action("Text Cleaned",f"column:Name")
            
        if "City" in clean_df.columns:
            clean_df["City"] = clean_df["City"].astype(str).str.title().str.strip()
            log_action("Text Cleaned",f"column:City")
        
        if "Country" in clean_df.columns:
            clean_df["Country"] = clean_df["Country"].astype(str).str.upper().str.strip()
            log_action("Text Cleaned",f"column:Country")
        
        if "Email" in clean_df.columns:
            clean_df["Email"] = clean_df["Email"].astype(str).str.lower().str.strip()
            clean_df = clean_df[
                clean_df["Email"].astype(str).str.contains(r"^[\w\.-]+@[\w\.-]+\.\w+$",na = False)
            ]
            count = clean_df["Email"].astype(str).str.contains(r"^[\w\.-]+@[\w\.-]+\.\w+$").sum()
            log_action("Email Cleaned",f"Valid emails count:{count}/{len(clean_df)}")
        
        if "PhoneNumber" in clean_df.columns:
            clean_df["PhoneNumber"] = clean_df["PhoneNumber"].astype(str).str.replace(r"\D","",regex = True)
            log_action("PhoneNumber Cleaned",f"Non-digit characters removed")
        
        
        #save the clean dataframe
        cleaned_path = file_path.replace(".csv","_cleaned.csv")
        clean_df.to_csv(cleaned_path,index = False)
        log_action("Cleaned file saved",f"at {cleaned_path}")
        
        #insights generation
        log_action("Insight genrate started",f"File:{cleaned_path}")
        insights = InsightGenerator(clean_df,log_info={"file_path":cleaned_path})
        insight_to_json = insights.to_json()
        log_action("Insight Generation completed",f"File:{cleaned_path},Insights:{json.dumps(insight_to_json)}")
        # adding tthe data quality insights
        # data_qulity = insights.data_quality_score()
        # log_action("Data quality score computed",f"Score:{data_qulity.get('data_quality_score','N/A')}")
        #path given for report 
        report_dir = os.path.dirname(file_path)
        os.makedirs(report_dir,exist_ok=True)
        #Generate report pdf
        report_filename = os.path.join(report_dir, os.path.basename(file_path).replace("csv","_report.pdf"))
        report_result = insights.generate_report(report_filename)
        actual_report_path = report_result.get("file")
        log_action("Report generated",f"at {report_result.get('report_path','N/A')}")
        
        #define export path before copy
        export_time = datetime.now().strftime("%Y%m%d_%H%M%S")
        export_dir = os.path.join("output",f"run_{export_time}")
        os.makedirs(export_dir, exist_ok=True)
        pdf_export_path = os.path.join(export_dir,os.path.basename(report_filename))
        
        #now copying
        if os.path.exists(actual_report_path):
            shutil.copy2(actual_report_path,pdf_export_path)
        else:
            log_action("Report file missing",f"Expected at {actual_report_path}")
        
        #saving the artifacts
        export_time = datetime.now().strftime("%Y%m%d_%H%M%S")
        export_dir = os.path.join("output",f"run_{export_time}")
        os.makedirs(export_dir, exist_ok=True)
        
        #Defien all outputs
        cleanned_export_path = os.path.join(export_dir,os.path.basename(cleaned_path))
        pdf_export_path = os.path.join(export_dir,os.path.basename(report_filename))
        insight_export_path = os.path.join(export_dir,"insights.json")
        metadata_export_path = os.path.join(export_dir,"metadata.json")
        
        #adding intergrity report to insights json
        intergrity_result = insights.validate_data_intergrity(clean_df)
        log_action("Data intergrity validation completed",f"Score:{intergrity_result.get('data_quality_score','N/A')}")
        
        #copy or move genrated files to export dir
        shutil.copy2(cleaned_path,cleanned_export_path)
        shutil.copy2(report_filename,pdf_export_path)
        
        #save insights json
        with open(insight_export_path,"w") as f:
            json.dump(insight_to_json,f,indent=4)
        
        #prepare metadata info 
        metadata = {
            "timestamp":export_time,
            "original_file":file_path,
            "cleaned_file":cleanned_export_path,
            "report_file":pdf_export_path,
            "insights_file":insight_export_path,
            "data_quality_score":insight_to_json.get("data_quality",{}).get("data_quality_score","N/A"),
            "total_rows":len(clean_df),
            "total_columns":len(clean_df.columns.tolist())
        }
        
        #save metadata
        with open(metadata_export_path,"w") as f:
            json.dump(metadata,f,indent=4)
        
        log_action("All artifacts saved",f"Export dir:{export_dir}")
        
        return{
            "code":code,
            "cleaned_file":cleaned_path,
            "preview":clean_df.head(5).to_dict(orient = "records"),
            "insights":insight_to_json,
            "integrity_report": intergrity_result
        }
    except Exception as e:
        return handle_error(e,step="Code Execution")



FORBIDDEN_PATTERNS = [
    r"os\.",r"subprocess",r"open\(",r"sys\.",r"shutil",r"eval",r"exec"
]   
        
def validate_and_fix_code(code:str,file_path:str,validate_columns:list)-> str:
    try:
        #1 remove forbidden patterns
        for pattern in FORBIDDEN_PATTERNS:
            if re.search(pattern,code):
                log_action("Unsafe code detected",f"Pattern:{pattern}")
                raise ValueError(f"Unsafe code detected:{pattern}")
        
        #extra cleanup stepps
    #     bad_prefixes = [
    #     "Here is", 
    #     "Output:", 
    #     "Working code", 
    #     "import pandas as pd"  # remove re-import
    # ]
    #     for bad in bad_prefixes:
    #         if code.startswith(bad):
    #             code = code.split("\n",1)[-1]
    #     log_action("Code Prefix Cleaned",f"Removed bad prefixes if any")
        
    #     #2 Remove file path re-definations
    #     code = re.sub(r"file_path\s*=.*","",code)
        
    #     #3 Fix inplace misuse
    #     fixed_lines = []
    #     for line in code.splitlines():
    #         if".fillna(" in line and "inplace=True" in line and "=" in line:
    #             #remove assingment if in place is true 
    #             line = line.split("=",1)[1].strip()
    #         fixed_lines.append(line)
    #     code  = '\n'.join(fixed_lines).strip()
        
    #     #4 Esure that only valid columns are refrenced
    #     for line in code.splitlines():
    #         if "df[" in line:
    #             matches = re.findall(r"df\[['\"](.+?)['\"]\]",line)
    #             for col in matches:
    #                 if col not in validate_columns:
    #                     log_action("Invalid column referenced",f"Column:{col}")
    #                     raise ValueError(f"Invalid column referenced:{col}. Allowed columns are:{validate_columns}")
        
    #     #5 ensure csv is read only once,not overwritten
    #     code = re.sub(r"pd\.read_csv\(.*\)",f"pd.read_csv(r'{file_path}')",code , flags= re.DOTALL)
        
        return code.strip()
    except Exception as e:
        return handle_error(e,step="Code Validation")
    

# async def attempt_self_correction(code:str,file_path:str,valid_columns:list,error_msg:str)-> str:
#     """
#     Try to automatically fix the code using the LLM based on the given error message.
#     Returns the corrected code if successful, or the original code as fallback.
#     """
#     try:
#         correction_prompt = f"""You previously wrote Python code to clean a DataFrame, but it failed with this error:
# {error_msg}

# Please fix ONLY the problematic part while keeping the rest intact.
# Use only these valid columns: {valid_columns}.
# Output valid Python code for pandas — no comments, markdown, or explanations.
# """

#         result = await call_llm(correction_prompt)
#         if "error" in result:
#             log_action("Self-correction failed",f"LLM error: {result['error']}")
#             return code  # Return original code if LLM call fails
        
#         new_code = result.get("response","").replace("```","").strip()
#         new_code = new_code.replace("))",")")
#         new_code = re.sub(r"\)\s*\)",")",new_code)
#         new_code = re.sub(r"\(\s*\(","(",new_code)
#         log_action("Self-correction attempted",f"Original code length: {len(code)},new code length: {len(new_code)}")
#         return new_code if new_code else code
#     except Exception as e:
#         handle_error(e,step="Self-correction")
#         return code
    
# def sanitize_llm_code(raw_reponse:str) -> str:
#     """Clean LLM text output and remove markdown, triple brackets or unwanted prefixes"""
#     #convertdict to string if needed 
#     if isinstance(raw_reponse,dict):
#         raw_reponse = raw_reponse.get("response","")
#     code = str(raw_reponse).strip()
    
#     # --- FIXED SANITIZATION BLOCK ---
#     code = code.replace("```python", "")
#     code = re.sub(r"^```[a-zA-Z]*", "", code)
#     code = re.sub(r"```$", "", code)

#     # 🧩 Remove any stray closing or opening brackets from start/end
#     code = re.sub(r"^[\)\]\}]+", "", code)   # from start
#     code = re.sub(r"[\)\]\}]+$", "", code)   # from end ✅ FIXED LINE

#     # Collapse duplicates and clean formatting
#     code = re.sub(r"\)+", ")", code)
#     code = re.sub(r"\(+", "(", code)
#     code = re.sub(r"\n+", "\n", code).strip()
    
#     #remove leading and trailing quotes
#     code = code.strip('"\'')
    
#     #remove extraexpalntory text befor code starts
#     bad_prefixes = [
#         "Here is",
#         "Output:",
#         "Working code",
#         "python",
#         "```python"
#     ]
    
#     for bad in bad_prefixes:
#         if code.startswith(bad):
#             code = code.split("\n", 1)[-1]
    
#     return code.strip()


# def is_balanced(code:str) -> bool:
#     """Basic check for balanced parentheses, brackets, and quotes in the code."""
#     stack = []
#     pairs = {"(": ")", "[": "]", "{": "}"}
#     quotes = {"'",'"'}
#     for ch in code:
#         if ch in '({[':
#             stack.append(ch)
#         elif ch in ']})':
#             if not stack or stack[-1] != pairs[ch]:
#                 return False
#             stack.pop()
#         elif ch in quotes:
#             if stack and stack[-1]==ch:
#                 stack.pop()
#             else:
#                 stack.append(ch)
#     return  not stack

# async def run_in_executor_subprocess(df:pd.DataFrame, code:str):
#     """Run LLM genrated code in isolated executor subprocess"""
    
#     try:
#         with tempfile.TemporaryDirectory() as tmp_dir:
#             input_pickle = os.path.join(tmp_dir,"input.pkl")
#             output_pickle = os.path.join(tmp_dir,"output.pkl")
            
#             #save payload
#             payload = {
#                 "df_path": os.path.join(tmp_dir,"df.pkl"),
#                 "code": code
#             } 
#             df.to_pickle(payload["df_path"])
#             with open(input_pickle,"wb") as f:
#                 pickle.dump(payload,f)
                
#             #run subprocess
#             cmd = [sys.executable,"executor_runner.py",input_pickle,output_pickle]
#             process = await asyncio.create_subprocess_exec(
#                 *cmd,stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
#             )
#             stdout,stderr = await process.communicate()
            
#             if process.returncode != 0:
#                 error_message = stderr.decode().strip() or stdout.decode().strip()
#                 return handle_error(Exception(error_message),step="Executor Subprocess")
#             #parse json result
#             stdout_decodded = stdout.decode().strip()
#             stderr_decoded = stderr.decode().strip()
            
#             if not stdout_decodded.startswith("{"):
#                 log_action("Executor subprocess stderr",f"{stderr_decoded}")
#                 return handle_error(Exception("Invalid executor output"),step="Executor Subprocess")
#             try:
#                 result = json.loads(stdout_decodded)
#                 if result.get("status") != "success":
#                     return handle_error(Exception(result.get("message","Executor failed")),step="Executor Subprocess")
#             except json.JSONDecoderError:
#                 return handle_error(Exception("Failed to parse executor output"),step="Executor Subprocess")
#             cleaned_df = pd.read_pickle(output_pickle)
#             log_action("Executor subprocess completed",f"Rows:{len(cleaned_df)}, Columns:{cleaned_df.columns.tolist()}")
#             return cleaned_df
#     except Exception as e:
#         return handle_error(e,step="Executor Subprocess")
                    
    
    
        