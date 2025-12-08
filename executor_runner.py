import sys, pickle, json, traceback, pandas as pd
import re
from datetime import datetime

def safe_exec(code,df):
    restricted_globlas = {"__builtins__":{"len":len,"range":range,"min":min,"max":max,"sum":sum}}
    local_env = {"df":df,"pd":pd}
    code = re.sub(r"print\s*\(.*?\)", "", code)
    exec(code,restricted_globlas,local_env)
    return local_env.get("df",df)


def main(input_pickle, output_pickle):
    try:
        # load input data
        with open(input_pickle,"rb") as f:
            payload = pickle.load(f)
        
        df = pd.read_pickle(payload["df_path"])
        code = payload["code"]
        code = re.sub(r"^[\)\]\}]+", "", code)   # remove leading brackets
        code = re.sub(r"[\)\]\}]+$", "", code)   # remove trailing ones
        code = re.sub(r"\)+", ")", code)         # collapse duplicate )
        code = re.sub(r"\(+", "(", code)
        code = re.sub(r"\n+", "\n", code).strip()
        if code.count("(") != code.count(")"):
            print(json.dumps({
                "status":"error",
                "message": "Unmatched parentheses in generated code.",
                "timestamp": datetime.now().isoformat()
            }))
            sys.exit(1)
        try:
            compile(code,"<string>","exec")
        except SyntaxError as se:
            print(json.dumps({
                "status":"error",
                "message": f"Syntax Error in generated code: {str(se)}",
                "traceback": traceback.format_exc(),
                "timestamp": datetime.now().isoformat()
            }))
            sys.exit(1)
         
        #execute code safely
        cleaned_df = safe_exec(code,df)
        cleaned_df.to_pickle(output_pickle)
        
        #return success message to parant
        result = {
            "status":"success",
            "rows": len(cleaned_df),
            "cols": list(cleaned_df.columns),
            "timestamp": datetime.now().isoformat()
        }
        print("RAW EXEC CODE START >>>", file=sys.stderr)
        print(code, file=sys.stderr)
        print("<<< RAW EXEC CODE END", file=sys.stderr)
        print(json.dumps(result))
        sys.exit(0)
    except Exception as e:
        #return structre error output
        err = {
            "status":"error",
            "message": str(e),
            "traceback": traceback.format_exc(),
            "timestamp": datetime.now().isoformat()
        }
        print(json.dumps(err))
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(json.dumps({
            "status":"error",
            "message":"Usage: executor.py <input_pickle> <output_pickle>",
        }))
        sys.exit(2)
    main(sys.argv[1],sys.argv[2])
            