import streamlit as st
import pandas as pd
import plotly.express as px
from orchestrator import DataProcessingOrchestrator

#insitating the orchestrator
orchestrator = DataProcessingOrchestrator()

#Page Title
st.set_page_config(page_title="Data Cleaning Storyboard",layout="wide")
st.title("Data Cleaning storyboard")

#fetching the latest run
result = orchestrator.get_latest_run_data(file_id="")


if result["status"] == "success":
    story = result["storytelling"]
    raw_data = result["raw_data"]
    st.header(story["summary"])
    #================= metric section ===============================#
    st.markdown("### key matircs")
    col1,col2 = st.columns(2)
    row_cleand = story["key_metrics"].get("row_cleaned",0)
    issues_detected = story["key_metrics"].get("issues_detected",0)
    
    
    col1.metric("Rows_cleaned",row_cleand)
    col2.metric("Issues_detected",issues_detected)
    
    #======================Data Qualit Score===========================#
    data_quality = raw_data.get("insights",{}).get("data_quality",{}).get("data_quality_score",None)
    if data_quality is not None:
        st.metric("Data Quality Score",f"{data_quality}/100")
        
    #=========================Missing Values Visualization=================
    st.markdown("### Missing Value Analysis")
    missing = raw_data.get("insights",{}).get("missing_values",[])
    missing_dict = raw_data.get("summary",{}).get("missing_percentage_per_column",{})
    
    if missing_dict:
        missing_df =pd.DataFrame(list(missing_dict.items()),columns=["Column","Missing %"])
        fig = px.bar(missing_df, x= "Column", y = "Missing %", color="Missing %",title="Missing value per column")
        st.plotly_chart(fig,use_container_width=True)
    else:
        st.info("No missing value detected in the dataset")
    
    #========================= Correlation Analysis ===========================
    st.markdown("### Top Correlation")
    correlations = raw_data.get("summary",{}).get("top_corelations",[])
    if correlations:
        corr_df = pd.DataFrame(correlations)
        fig_corr = px.bar(
            corr_df,
            x="Feature1",
            y= "AbsCorrelation",
            color="Feature2",
            title="Top Feature correlation",
            text="Correlation"
        )
        st.plotly_chart(fig_corr,use_container_width=True)
    else:
        st.info("No strong correlation found")
    
    #============================ Actionable Instights ===================
    st.markdown("### Actonable Insights")
    actionable = raw_data.get("summary",{}).get("recomendation_actions",[])
    if actionable:
        for action in actionable:
            st.sucess(f"{action}")
    else:
        st.info("No actionable recomandation found")
    
    #======================== Integrity Report ============================
    st.markdown("### Data Integrity Report ")
    st.json(raw_data.get("integrity_report",{}))
        
else:
    st.error(result.get("Message","No recent data processing is run found"))
    st.info("Please run the orchestrator first to generate results.")
