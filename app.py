import streamlit as st
import pandas as pd
import plotly.express as px

# 페이지 설정
st.set_page_config(
    page_title="한국 영화시장 분석",
    page_icon="🎬",
    layout="wide"
)

# 데이터 불러오기
df = pd.read_csv("movie_data_2025.csv")
movie = pd.read_csv("movie_summary_2025.csv")
monthly = pd.read_csv("monthly_summary_2025.csv")

df["date"] = pd.to_datetime(df["date"])
df["월"] = df["date"].dt.month

# 제목
st.title("한국 영화시장의 흥행 구조 분석")
st.caption("2025년 일별 박스오피스 상위 10위 데이터를 활용한 분석")

st.divider()

# 사이드바 필터
st.sidebar.header("분석 조건")

selected_month = st.sidebar.multiselect(
    "분석 월 선택",
    options=sorted(df["월"].unique()),
    default=sorted(df["월"].unique())
)

# 데이터 필터링
filtered_df = df[df["월"].isin(selected_month)]

# 주요 지표
total_audience = filtered_df["audiCnt"].sum()
total_sales = filtered_df["salesAmt"].sum()
movie_count = filtered_df["movieCd"].nunique()

col1, col2, col3 = st.columns(3)

col1.metric("누적 관객 수", f"{total_audience:,}명")
col2.metric("누적 매출액", f"{total_sales / 100000000:.1f}억 원")
col3.metric("분석 영화 수", f"{movie_count:,}편")

st.divider()

# 차트 1. 월별 관객 수
st.subheader("1. 월별 관객 수 추이")

monthly_filtered = monthly[
    monthly["월"].isin(selected_month)
]

fig1 = px.bar(
    monthly_filtered,
    x="월",
    y="관객수",
    title="월별 박스오피스 상위 10위 영화 관객 수"
)

st.plotly_chart(fig1, use_container_width=True)

# 차트 2. 영화별 관객 수 TOP 10
st.subheader("2. 관객 수 상위 영화 TOP 10")

top10 = (
    filtered_df.groupby("movieNm", as_index=False)["audiCnt"]
    .sum()
    .sort_values("audiCnt", ascending=False)
    .head(10)
)

fig2 = px.bar(
    top10,
    x="audiCnt",
    y="movieNm",
    orientation="h",
    title="관객 수 상위 10개 영화",
    labels={"audiCnt": "관객 수", "movieNm": "영화"}
)

fig2.update_layout(yaxis={"categoryorder": "total ascending"})

st.plotly_chart(fig2, use_container_width=True)

# 차트 3. 상영 횟수와 관객 수
st.subheader("3. 상영 횟수와 관객 수의 관계")

movie_filtered = (
    filtered_df.groupby("movieNm", as_index=False)
    .agg(
        관객수=("audiCnt", "sum"),
        상영횟수=("showCnt", "sum"),
        스크린수=("scrnCnt", "mean")
    )
)

fig3 = px.scatter(
    movie_filtered,
    x="상영횟수",
    y="관객수",
    size="스크린수",
    hover_name="movieNm",
    title="영화별 상영 횟수와 관객 수"
)

st.plotly_chart(fig3, use_container_width=True)

# 차트 4. 월별 매출액
st.subheader("4. 월별 매출액 추이")

fig4 = px.line(
    monthly_filtered,
    x="월",
    y="매출액",
    markers=True,
    title="월별 박스오피스 매출액"
)

st.plotly_chart(fig4, use_container_width=True)

# 데이터 표
with st.expander("원본 데이터 확인"):
    st.dataframe(filtered_df, use_container_width=True)

st.caption(
    "자료: 영화진흥위원회 KOBIS 일별 박스오피스 API. "
    "본 분석은 일별 박스오피스 상위 10위 영화에 한정됩니다."
)
