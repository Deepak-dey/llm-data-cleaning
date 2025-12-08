import asyncio
import os
from datetime import datetime
import json
import aiofiles
from pathlib import Path
from services import save_uploaded_file,execute_cleaning_code
from logger_module import log_action, handle_error

class DataProcessingOrchestrator:
    def __init__(self,upload_dir ="upload",output_dir="output"):
        self.upload_dir = upload_dir
        self.output_dir = output_dir
        self.base_path = Path(output_dir)
        os.makedirs(upload_dir,exist_ok=True)
        os.makedirs(output_dir,exist_ok=True)
        
    async def process_file(self,file_or_path,user_instructions:str):
        try:
            #Step Determine if we received a path or UploadFile
            if isinstance(file_or_path,str):
                file_path = file_or_path
                file_id = os.path.basename(file_path)
                log_action("File path received for processing",f"Path:{file_path}")
            else:
                #Save the uploaded file
                file_path = await save_uploaded_file(file_or_path,self.upload_dir)
                file_id = file_or_path.filename
                log_action("File uploaded for processing",f"File saved at {file_path},file uploaded:{file_or_path.filename}")
            
            #Execute cleaning code generation and execution
            result = await execute_cleaning_code(file_path, user_instructions)
            
            if "error" in result:
                return handle_error(Exception(result["error"]),step="Code Execution in Orchestration")
            
            #move all output files to orchestrator output dir
            time_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            final_dir = os.path.join(self.output_dir,f"run_{time_stamp}")
            os.makedirs(final_dir,exist_ok=True)
            
            #save summary.json for storyline dasboard
            summary_path = os.path.join(final_dir,"summary.json")
            async with aiofiles.open(summary_path,"w") as f:
                await f.write(json.dumps(result, indent=4,default=str))
            
            log_action("Moving output files to orchestrator output dir",f"Output dir:{final_dir}")
            
            return{
                "status":"success",
                "file_id":file_id,
                "timestamp":time_stamp,
                "cleaned_preview":result.get("preview",[]),
                "insights":result.get("insights",{}),
                "integrity_report": result.get("integrity_report",{})
            }
        
        
        except Exception as e:
            return handle_error(e,step="File Processing Orchestration")
    
    #Stroy telling method to describe the orchestration steps
    def get_latest_run_data(self, file_id:str):
        """
        This function retrieves the latest processed run and generates
        storytelling + metrics + chart-ready data for dashboard visualization.
        """
        try:
            runs = [d for d in self.base_path.glob("run_*") if d.is_dir()]
            if not runs:
                return {"status":"error","message":"No processed runs found."}
            
            #Sort by modification time (latest first)
            latest_run = max(runs, key=lambda d: d.stat().st_mtime)
            summary_path = latest_run / "summary.json"
            
            
            if not summary_path.exists():
                return{"Status":"Error","Message":f"No summary file found in {latest_run.name}."}
            
            #load json data
            with open(summary_path,"r") as f:
                data = json.load(f)
                
            #auto dtect file_id
            if not file_id:
                file_id = data.get("file_id") or "unknown_file"
                
            
            #adding storytelling layer
            storytelling = {
                "run_id": latest_run.name,
                "summary": f"The latest data cleaning run ({latest_run.name}) processed file '{file_id}' successfully.",
                "key_metrics": {
                    "rows_cleaned": len(data.get("cleaned_preview", [])),
                    "issues_detected": len(data.get("integrity_report", {}).get("issues", []))
                    if isinstance(data.get("integrity_report"), dict) else 0
                },
                "charts": {
                    "cleaning_distribution": data.get("insights", {}),
                    "integrity_trends": data.get("integrity_report", {})
                }
            }
            
            return {"status": "success", "storytelling": storytelling, "raw_data": data}
        
        except Exception as e:
            return handle_error(e, step="Dashboard Data Retrieval")
            



