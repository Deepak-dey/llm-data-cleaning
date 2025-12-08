import pandas as pd
import numpy as np
from reportlab.platypus import SimpleDocTemplate, Paragraph,Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from pathlib import Path
from logger_module import log_action, handle_error

class InsightGenerator:
    def __init__(self, df: pd.DataFrame, log_info:dict):
        self.df = df
        self.log_info = log_info or {}
    
    def generate_summary(self):
        """
        Generate a base level insight o fthe cleaning dataset
        """
        
        try:
            total_rows = len(self.df)
            total_columns = len(self.df.columns)
            
            missing_values_per_column = {
                col: int(val) for col, val in self.df.isnull().sum().to_dict().items()
            }
            
            summary = {
                "total_rows": total_rows,
                "total_columns": total_columns,
                "columns":list(self.df.columns),
                "columns_types": self.df.dtypes.astype(str).to_dict(),
                "missing_values_per_column":missing_values_per_column,
                "duplicate_rows": int(self.df.duplicated().sum())
            }
            
            #calculate the missing value %
            missing_percentage = {col: float(round(val/total_rows*100,2)) for col, val in self.df.isnull().sum().to_dict().items()}
            summary["missing_percentage_per_column"] = missing_percentage
            
            #correlation of the data
            matrix_df = self.df.select_dtypes(include=[np.number])
            if not matrix_df.empty and matrix_df.shape[1]>1:
                corr_matrix = matrix_df.corr(numeric_only=True)
                
                corr_pairs = (
                    corr_matrix.unstack().dropna().reset_index()
                )
                
                corr_pairs.columns = ["Feature1","Feature2","Correlation"]
                
                #remove self correlation 
                corr_pairs = corr_pairs[corr_pairs["Feature1"] != corr_pairs["Feature2"]]
                
                #take absolute value and sort
                corr_pairs["AbsCorrelation"] = corr_pairs["Correlation"].abs()
                corr_pairs = corr_pairs.sort_values(by="AbsCorrelation",ascending=False).head(5)
                
                top_corr = [
                    {
                        "Feature1":str(row["Feature1"]),
                        "Feature2":str(row["Feature2"]),
                        "Correlation":float(row["Correlation"]),
                        "AbsCorrelation":float(row["AbsCorrelation"])
                    }
                    for _,row in corr_pairs.iterrows()
                ]
                
                summary["top_correlations"] = top_corr
                log_action("Correlation analysis completed",f"Top correlations:{top_corr}")
                
            
            else:
                summary["top_correlations"] = []
                log_action("Correlation analysis skipped",f"Not enough numeric columns")

                
            
            #logging the insight generation
            log_action("Insight summry genrated",f"Rows:{total_rows},Columns:{total_columns}")
            log_action("Missing value analysis",str(missing_percentage))
            log_action("Duplicate count",f"{summary['duplicate_rows']}")
            
            
            return summary
        
        except Exception as e:
            return handle_error(e,step="Insight Generation")
    
    def data_quality_score(self):
        """compute an overall data quality score based on missing values and duplicates"""
        try:
            #generate the summary first
            summary = self.generate_summary()
            
            
            #extract required info
            missing_percentage_values = summary["missing_percentage_per_column"].values()
            avg_missing = sum(missing_percentage_values)/len(missing_percentage_values) if missing_percentage_values else 0
            missing_score = max(0,100-avg_missing)
            
            total_rows = summary["total_rows"]
            duplicate_rows = summary["duplicate_rows"]
            duplicate_ratio = duplicate_rows/total_rows if total_rows>0 else 0
            duplicate_ratio = max(0, 100 - (duplicate_ratio*100))
            
            
            non_object_cols = sum(1 for dtype in summary["columns_types"].values() if dtype !="object")
            tottal_columns = summary["total_columns"]
            type_ratio = non_object_cols/tottal_columns if tottal_columns>0 else 0
            type_score = type_ratio*100
            
            quality_score = round(
                (missing_score*0.4)+(duplicate_ratio*0.4)+(type_score*0.2),2
            )
            log_action("Data Quality Score calculated",f"Score:{quality_score}")
            return {"data_qulity_score":quality_score}
        except Exception as e:
            return handle_error(e,step="Data Quality Score Calculation")
        
    def generate_actionable_insights(self):
        """
        Analyze summary + quality score to produce actionable recommendations
        """
        try:
            summary = self.generate_summary()
            quality_score = self.data_quality_score().get("data_qulity_score",0)
            
            insights = {
                "missing_values":[],
                "duplicate_data_insights":[],
                "correlation_insights":[],
                "recommendation_actions":[],
                "data_quality_score":quality_score
            }
            
            #missing value insights
            for col, pct in summary["missing_percentage_per_column"].items():
                if pct > 30:
                    insights["missing_values"].append(
                        f"column '{col}' has {pct}% missing values - consier dropping or imputing."
                    )
                elif pct > 10:
                    insights["missing_values"].append(
                        f"column '{col}' has {pct}% missing values - consier dropping or imputing using mean/median."
                    )
            
            #Duplicate data insights
            if summary["duplicate_rows"] > 0:
                insights["duplicate_data_insights"].append(
                    f"{summary["duplicate_rows"]} duplicate rows found - consider removing duplicates."
                )
            
            #Correlation insights
            for corr in summary.get("top_correlations",[]):
                if abs(corr["Correlation"]) > 0.0:
                    insights["correlation_insights"].append(
                        f"'{corr["Feature1"]}' and '{corr["Feature2"]}' are highly correlated ({corr['Correlation']:.2f})."
                        )
            
            #Recommendation action based on quality score 
            if quality_score < 70:
                insights["recommendation_actions"].append(
                    "Good data quality but can be improved - focus on reducing missing values and duplicates."
                )
            elif quality_score < 90:
                insights["recommendation_actions"].append(
                    "Good dataquality but can be improved by reducing missing values."
                )
            else:
                insights["recommendation_actions"].append(
                    "Data quality is excellent!"
                )
            log_action("Actionable insights generated", f"Score:{quality_score}")
            
            return insights
        except Exception as e:
            return handle_error(e,step="Actionable Insight Generation")
    
    def detect_outliers_and_imbalance(self, target_col = None):
        """
        Detect numeric outliers and class imbalance (if target_col_provided)
        """
        try:
            numeric_cols = self.df.select_dtypes(include=[np.number]).columns
            outlier_summary = {}
            
            
            for col in numeric_cols:
                Q1 = self.df[col].quantile(0.25)
                Q3 = self.df[col].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - 1.5*IQR
                upper_bound = Q3 + 1.5*IQR
                outliers = ((self.df[col]<lower_bound) | (self.df[col]>upper_bound)).sum()
                outlier_percentage = round((outliers/len(self.df))*100,2) if len(self.df)>0 else 0
                outlier_summary[col]={
                    "outlier":int(outliers),
                    "outlier_percentage":float(outlier_percentage)
                }
            
            imbalance_summary = None
            if target_col and target_col in self.df.columns:
                value_counts = self.df[target_col].value_counts(normalize = True) *100
                imbalance_summary = {str(k): round(v,2) for k,v in value_counts.items()}
            log_action("Outlierdetection completed",str(outlier_summary))
            if imbalance_summary:
                log_action("Class imbalance detection completed",f"Target:{target_col},Distribution:{imbalance_summary}")
            return {
                "Outlier_Summary":outlier_summary,
                "Imbalance_Summary":imbalance_summary
            }
        except Exception as e:
            return handle_error(e,step="Outlier and Imbalance Detection")
            
    def generate_report(self,filename = "data_insight_report.pdf"):
        """
        Generate a PDF report which includes summary, quality score, actionable insights, outliers and imbalance
        """
        try:
            #path of the pdf where it is going to save 
            Path("output").mkdir(parents=True, exist_ok=True)
            
            #document prepartion
            data = self.to_json()
            filepath = Path("output") /Path(filename)
            filepath = filepath.resolve()
            doc = SimpleDocTemplate(str(filepath), pagesize = A4)
            style = getSampleStyleSheet()
            flow = []
            
            #Tittle
            flow.append(Paragraph("<b>Automated Data Insight Report</b>", style["Title"]))
            flow.append(Spacer(1,20))
            
            #Section 1: Summary
            flow.append(Paragraph("<b>Dataset Summary</b>", style["Heading2"]))
            for key, value in data["summary"].items():
                safe_value = value if not isinstance(value,(int,str,float)) else str(value)
                flow.append(Paragraph(f"{key}:{safe_value}", style["Normal"]))
            flow.append(Spacer(1,12))
            
            #Section2 Data Quality Score
            flow.append(Paragraph("<b>Actionable Insights</b>", style["Heading2"]))
            for section, insights in data["actionable_insights"].items():
                flow.append(Paragraph(f"<u>{section}</u>",style["Heading3"]))
                if isinstance(insights, list):
                    for i in insights:
                        flow.append(Paragraph(f". {i}",style["Normal"]))
                else:
                    flow.append(Paragraph(str(insights),style["Normal"]))
                flow.append(Spacer(1,6))
            
            #Section 3: Outliers and Imbalance
            flow.append(Paragraph("<b>Outlier & Imbalance Detection</b>", style["Heading2"]))
            outlier_data = data.get("outlier_imbalance",{})
            for section, info in outlier_data.items():
                flow.append(Paragraph(f"<u>{section}</u>",style["Heading3"]))
                if isinstance(info, dict):
                    for k,v in info.items():
                        flow.append(Paragraph(f"{k}:{v}",style["Normal"]))
                elif info:
                    flow.append(Paragraph(str(info),style["Normal"]))
                else:
                    flow.append(Paragraph("No Imbalance detected or target column not provided",style["Normal"]))
                flow.append(Spacer(1,6))
            #Build the PDF
            doc.build(flow)
            log_action("PDF report generated",f"filebame:{filepath}")
            return{"Status":"Success","file":str(filename)}
        except Exception as e:
            return handle_error(e,step="PDF Report Generation") 
            
    def validate_data_intergrity(self, df):        
        """perfrom data validation checks on the clean dataframe
        and rturn intergrity report"""
        try:
            integrity_report = {}
            
            #missing values check
            missing_report = df.isnull().mean()*100
            integrity_report["Missing_values_percentage"] = missing_report.to_dict()
            
            #duplicate rows
            integrity_report["duplicate_rows"] = int(df.duplicated().sum())
            
            #column schema consistency
            integrity_report["column_types"] = {
                col:str(dtype) for col, dtype in df.dtypes.items()
            }
            
            #Outlier & Imbalance check
            outlier_imbalance = self.detect_outliers_and_imbalance()
            integrity_report["Outliers"] = outlier_imbalance.get("outlier_summary",{})
            integrity_report["Imbalance"] = outlier_imbalance.get("imbalance_summary",None)
            
            #compute overall integrity score
            missing_penalty = missing_report.mean() *0.4
            duolicate_penalty = (integrity_report["duplicate_rows"]/len(df)*100)*0.3 if len(df)>0 else 0
            outlier_penalty = np.mean(
                [info["outlier_percentage"] for info in integrity_report["Outliers"].values()]
            )*0.3 if integrity_report["Outliers"] else 0
            
            intergrity_score = max(0,round(100 - (missing_penalty + duolicate_penalty + outlier_penalty),2))
            integrity_report["Data_Intergrity_Score"] = intergrity_score
            
            log_action("Data intergrity validation completed",f"Score:{intergrity_score}")
            return integrity_report
        
        except Exception as e:
            return handle_error(e,step="Data Intergrity Validation")
        
        
    def to_json(self):
        """Retrun in json serializable format"""
        return{
            "summary":self.generate_summary(),
            "data_quality":self.data_quality_score(),
            "actionable_insights":self.generate_actionable_insights(),
            "outlier_imbalance":self.detect_outliers_and_imbalance()
        }
            