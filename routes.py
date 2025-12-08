from fastapi import APIRouter,File,UploadFile, Depends ,Query,Body
import os
from services import (save_uploaded_file,
                      preview_csv,
                      build_cleaning_prompt,
                      call_llm,
                      execute_cleaning_code)
from orchestrator import DataProcessingOrchestrator
import aiofiles
from logger_module import log_action, handle_error

router= APIRouter()

@router.get("/ping")
def ping():
    return {"message":"pong"}


@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    try:
        upload_dir = os.path.join(os.getcwd(), "upload")
        os.makedirs(upload_dir,exist_ok=True)
        saved_path = await save_uploaded_file(file,upload_dir)
        log_action("File uploaded",f"File saved at {saved_path},file uploaded:{file.filename}")
        return {"file_path":saved_path} 
    except Exception as e:
        return handle_error(e,step="File Upload Endpoint")


@router.get("/preview")
def privew_file(file_path: str = Query(..., description="Path of uploaded file")):
    try:
        log_action("File preview requested",f"Preview for file at {file_path}")
        preview = preview_csv(file_path)
        log_action("File preview generated",f"Preview for file at {file_path}")
        return preview
    except Exception as e:
        return handle_error(e,step="File Preview Endpoint") 


@router.post("/generate-prompt")
def generate_prompt(
    file_path:str = Body(...,embed=True),
    user_instructions:str = Body(...,embed=True)
):
    try:
        log_action("Prompt generation requested",f"File:{file_path},Instructions:{user_instructions}")
        prompt = build_cleaning_prompt(file_path,user_instructions)
        log_action("Prompt generated for file pathe",f"File:{file_path}")
        return{"prompt":prompt}
    except Exception as e:
        return handle_error(e,step="Prompt Generation Endpoint")

@router.post("/generate-code")
async def genrate_code(file_path:str = Body(...,embed = True),
                 user_instructions:str = Body(...,embed=True)
                 ):
    try:
        log_action("Code generation requested",f"File:{file_path},Instructions:{user_instructions}")
        prompt = build_cleaning_prompt(file_path,user_instructions)
        result =  await call_llm(prompt)
        
        code = result.get("response","")
        code = code.replace("```", "").replace("python", "").strip()
        code_lines = [line for line in code.splitlines() if not line.strip().startswith('#')]
        fixed_lines = []
        
        for line in code_lines:
            if".fillna(" in line and "=" in line:
                var_name, rest = line.split("=",1)
                line = rest.strip()
            fixed_lines.append(line)
        
        code = "\n".join(fixed_lines)
        log_action("Code generated",f"Code lines:{len(code.splitlines())}")
        return {"code":code}
    except Exception as e:
        return handle_error(e,step="Code Generation Endpoint")


@router.post("/execute-code")
async def execute_code(
    file_path:str = Body(...,embed=True),
    user_instructions:str = Body(...,embed=True)
):
    try:
        log_action("Code execution requested",f"File:{file_path},Instructions:{user_instructions}")
    #     result = await execute_cleaning_code(file_path,user_instructions)
    #     if "error" in result:
    #         log_action("Code execution failed",f"File:{file_path},Error:{result['error']}")
    #     else:
    #         log_action("Code executed successfully",f"File:{file_path}")
    #     return result
    # except Exception as e:
    #     return handle_error(e,step="Code Execution Endpoint")
        #check the file is exists
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found at path: {file_path}")
        
        # class DummyUploadFile:
        #     def __init__(self, path):
        #         self.path = path
        #         self.filename = os.path.basename(path)
                
        #     async def read(self):
        #         async with aiofiles.open(self.path,"rb") as f:
        #             return await f.read()
                
        # upload_file = os.path.join(os.getcwd(),"upload")
        # os.makedirs(upload_file,exist_ok=True)
        
        # save_file = await save_uploaded_file(DummyUploadFile(file_path),upload_file)
        
        # upload_file = DummyUploadFile(save_file)
        
        orchestrator = DataProcessingOrchestrator()
        result = await orchestrator.process_file(file_path,user_instructions)
        return result
    except Exception as e:
        return handle_error(e,step="Code Execution Endpoint")
    

@router.get("/dashboard")
async def get_dashboard(file_id:str = None):
    orchestrator = DataProcessingOrchestrator()
    data = orchestrator.get_latest_run_data(file_id)
    return data
    