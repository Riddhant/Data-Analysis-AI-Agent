import os
import glob
import streamlit as st
import pandas as pd
import plotly.express as px
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="Data Insights",
    page_icon="📊",
    layout="wide"
)

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "outputs")

# ── CSS ────────────────────────────────────────────────────
st.markdown("""
<style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


# ── Load latest cleaned file ───────────────────────────────
def load_latest_file():
    files = glob.glob(os.path.join(OUTPUT_DIR, "cleaned_*.csv"))
    if not files:
        return None, None
    latest = max(files, key=os.path.getctime)
    df = pd.read_csv(latest)
    return df, os.path.basename(latest)


# ── Ask Groq ───────────────────────────────────────────────
def ask_groq(question: str, df: pd.DataFrame, history: list) -> str:
    sample = df.head(30).to_csv(index=False)
    stats = df.describe(include='all').to_string()
    columns = list(df.columns)

    system_prompt = f"""You are a smart data analyst assistant.
You have access to a dataset with these columns: {columns}

Here is a sample of the data:
{sample}

Statistical summary:
{stats}

When answering:
- Be specific and cite actual numbers from the data
- If a chart would help, say exactly: CHART:<chart_type>:<x_column>:<y_column>
  Chart types: bar, line, pie, scatter
  Example: CHART:bar:Year:Sales
- Always explain your reasoning clearly
"""

    messages = [{"role": "system", "content": system_prompt}]
    for h in history[-6:]:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": question})

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=0.3,
        max_tokens=1024
    )
    return response.choices[0].message.content


# ── Parse chart from AI response ──────────────────────────
def parse_chart(response: str, df: pd.DataFrame):
    if "CHART:" not in response:
        return response, None

    lines = response.split('\n')
    clean_lines = []
    chart = None

    for line in lines:
        if line.strip().startswith("CHART:"):
            try:
                parts = line.strip().split(":")
                chart_type = parts[1].lower()
                x_col = parts[2]
                y_col = parts[3]

                if df[x_col].dtype == object or chart_type in ['bar', 'pie']:
                    plot_df = df.groupby(x_col)[y_col].sum().reset_index()
                else:
                    plot_df = df[[x_col, y_col]].dropna()

                if chart_type == 'bar':
                    chart = px.bar(plot_df, x=x_col, y=y_col,
                                   title=f"{y_col} by {x_col}",
                                   color_discrete_sequence=["#4F8BF9"])
                elif chart_type == 'line':
                    chart = px.line(plot_df, x=x_col, y=y_col,
                                    title=f"{y_col} over {x_col}", markers=True)
                elif chart_type == 'pie':
                    chart = px.pie(plot_df, names=x_col, values=y_col,
                                   title=f"{y_col} by {x_col}")
                elif chart_type == 'scatter':
                    chart = px.scatter(plot_df, x=x_col, y=y_col,
                                       title=f"{x_col} vs {y_col}")
            except Exception:
                pass
        else:
            clean_lines.append(line)

    return '\n'.join(clean_lines).strip(), chart


# ── Column Insights ────────────────────────────────────────
def show_column_insights(df: pd.DataFrame, col: str):
    st.markdown(f"### 📊 Insights: `{col}`")

    c1, c2, c3 = st.columns(3)

    if pd.api.types.is_numeric_dtype(df[col]):
        c1.metric("Mean", f"{df[col].mean():.2f}")
        c2.metric("Max", f"{df[col].max():.2f}")
        c3.metric("Min", f"{df[col].min():.2f}")

        ch1, ch2 = st.columns(2)
        with ch1:
            fig = px.histogram(df, x=col, title=f"Distribution of {col}",
                               color_discrete_sequence=["#4F8BF9"])
            st.plotly_chart(fig, use_container_width=True)
        with ch2:
            fig2 = px.box(df, y=col, title=f"Box Plot of {col}",
                          color_discrete_sequence=["#4F8BF9"])
            st.plotly_chart(fig2, use_container_width=True)
    else:
        counts = df[col].value_counts().reset_index()
        counts.columns = [col, 'Count']

        c1.metric("Unique Values", df[col].nunique())
        c2.metric("Most Common", df[col].mode()[0])
        c3.metric("Total Rows", len(df))

        ch1, ch2 = st.columns(2)
        with ch1:
            fig = px.bar(counts.head(10), x=col, y='Count',
                         title=f"Top 10 values in {col}",
                         color_discrete_sequence=["#4F8BF9"])
            st.plotly_chart(fig, use_container_width=True)
        with ch2:
            fig2 = px.pie(counts.head(8), names=col, values='Count',
                          title=f"{col} distribution")
            st.plotly_chart(fig2, use_container_width=True)

    nulls = df[col].isna().sum() + (df[col] == 'N/A').sum()
    st.info(f"🔍 Null / N/A values: **{nulls}** out of {len(df)} rows")


# ══════════════════════════════════════════════════════════
# MAIN APP
# ══════════════════════════════════════════════════════════

df, filename = load_latest_file()

if df is None:
    st.warning("⚠️ No cleaned data found. Send a CSV/Excel file to your Telegram bot first.")
    st.stop()

# ── Init session state ─────────────────────────────────────
if "show_chat" not in st.session_state:
    st.session_state.show_chat = False
if "messages" not in st.session_state:
    st.session_state.messages = []
if "selected_col" not in st.session_state:
    st.session_state.selected_col = None

# ── Header ─────────────────────────────────────────────────
st.title("📊 Data Insights Dashboard")
st.caption(f"File: `{filename}` — {len(df)} rows × {len(df.columns)} columns")
st.divider()

# ── Column selector buttons ────────────────────────────────
st.markdown("### 🗂 Click a column to explore its insights:")

cols_per_row = 6
col_chunks = [list(df.columns)[i:i+cols_per_row]
              for i in range(0, len(df.columns), cols_per_row)]

for chunk in col_chunks:
    btn_cols = st.columns(len(chunk))
    for i, col_name in enumerate(chunk):
        is_selected = st.session_state.selected_col == col_name
        label = f"✅ {col_name}" if is_selected else col_name
        if btn_cols[i].button(label, key=f"col_{col_name}", use_container_width=True):
            if st.session_state.selected_col == col_name:
                st.session_state.selected_col = None  # toggle off
            else:
                st.session_state.selected_col = col_name
            st.rerun()

st.divider()

# ── Column insights OR full table ─────────────────────────
if st.session_state.selected_col:
    show_column_insights(df, st.session_state.selected_col)
else:
    st.markdown("### 📋 Full Data Preview")
    st.dataframe(df, use_container_width=True, height=400)

    st.markdown("### 🔢 Dataset Overview")
    oc1, oc2, oc3, oc4 = st.columns(4)
    oc1.metric("Total Rows", len(df))
    oc2.metric("Total Columns", len(df.columns))
    oc3.metric("Numeric Columns", len(df.select_dtypes(include='number').columns))
    oc4.metric("Text Columns", len(df.select_dtypes(include='object').columns))

st.divider()

# ── Chatbot toggle button ──────────────────────────────────
chat_label = "✕ Close Chat" if st.session_state.show_chat else "💬 Ask AI About Your Data"
if st.button(chat_label, type="primary"):
    st.session_state.show_chat = not st.session_state.show_chat
    st.rerun()

# ── Chatbot panel ──────────────────────────────────────────
if st.session_state.show_chat:
    st.markdown("---")
    st.markdown("### 🤖 AI Data Assistant")
    st.caption("Ask anything about your data — I'll answer with charts and proof!")

    suggestions = [
        "What was the best year for sales?",
        "Show me the top 5 categories",
        "What is the trend over time?",
        "Which month had the highest revenue?"
    ]
    s_cols = st.columns(4)
    for i, s in enumerate(suggestions):
        if s_cols[i].button(s, key=f"sug_{i}", use_container_width=True):
            st.session_state.pending_question = s

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("chart") is not None:
                st.plotly_chart(msg["chart"], use_container_width=True)

    question = st.chat_input("Ask about your data...")

    if "pending_question" in st.session_state:
        question = st.session_state.pop("pending_question")

    if question:
        with st.chat_message("user"):
            st.markdown(question)
        st.session_state.messages.append({"role": "user", "content": question})

        with st.chat_message("assistant"):
            with st.spinner("Analyzing..."):
                raw = ask_groq(question, df, st.session_state.messages)
                clean_response, chart = parse_chart(raw, df)
                st.markdown(clean_response)
                if chart:
                    st.plotly_chart(chart, use_container_width=True)

        st.session_state.messages.append({
            "role": "assistant",
            "content": clean_response,
            "chart": chart
        })