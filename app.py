
import streamlit as st
import pandas as pd
import plotly.express as px
import requests
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# ==========================================
# 1. 기본 설정
# ==========================================

st.set_page_config(
    page_title="K-MOVIE | 한국 영화시장 분석",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

NAVY = "#17233B"
BLUE = "#4776E6"
CORAL = "#EF795D"
GRAY = "#64748B"

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Noto Sans KR', sans-serif;
    }

    .stApp {
        background-color: #F5F7FA;
    }

    [data-testid="stSidebar"] {
        background-color: #17233B;
    }

    [data-testid="stSidebar"] * {
        color: #FFFFFF !important;
    }

    .hero {
        background: linear-gradient(120deg, #17233B, #304D78);
        padding: 32px 36px;
        border-radius: 14px;
        color: white;
        margin-bottom: 25px;
    }

    .hero-label {
        color: #B8C9E4;
        font-size: 12px;
        letter-spacing: 2px;
        font-weight: 700;
    }

    .hero h1 {
        color: white;
        font-size: 32px;
        font-weight: 800;
        margin: 10px 0;
    }

    .hero p {
        color: #D5DEEC;
        font-size: 14px;
        margin-bottom: 0;
    }

    .section-title {
        color: #17233B;
        font-size: 21px;
        font-weight: 800;
        margin-top: 18px;
        margin-bottom: 4px;
    }

    .section-desc {
        color: #64748B;
        font-size: 13px;
        margin-bottom: 18px;
    }

    .info-card {
        background: white;
        padding: 18px 20px;
        border-radius: 11px;
        border: 1px solid #E5EAF1;
        margin-bottom: 12px;
    }

    .info-card h3 {
        color: #17233B;
        font-size: 15px;
        margin-bottom: 5px;
    }

    .info-card p {
        color: #64748B;
        font-size: 12px;
        margin-bottom: 0;
    }

    div[data-testid="stMetric"] {
        background: white;
        padding: 18px;
        border: 1px solid #E5EAF1;
        border-radius: 11px;
    }

    div[data-testid="stMetricLabel"] {
        color: #64748B;
    }

    div[data-testid="stMetricValue"] {
        color: #17233B;
        font-weight: 800;
    }

    h2, h3 {
        color: #17233B;
    }

    .footer {
        color: #94A3B8;
        font-size: 11px;
        text-align: center;
        padding: 25px 0 10px 0;
    }

    #MainMenu, footer {
        visibility: hidden;
    }
</style>
""", unsafe_allow_html=True)


# ==========================================
# 2. 데이터 불러오기
# ==========================================

@st.cache_data
def load_historical_data():
    data = pd.read_csv("movie_data_2025.csv")

    data["date"] = pd.to_datetime(
        data["date"].astype(str),
        format="%Y%m%d",
        errors="coerce"
    )

    numeric_cols = [
        "rank", "salesAmt", "salesShare",
        "audiCnt", "audiAcc", "scrnCnt", "showCnt"
    ]

    for col in numeric_cols:
        data[col] = pd.to_numeric(data[col], errors="coerce")

    data["월"] = data["date"].dt.month

    return data


df = load_historical_data()


# ==========================================
# 3. KOBIS 최신 박스오피스 API
# ==========================================

try:
    API_KEY = st.secrets["KOBIS_API_KEY"]
except Exception:
    API_KEY = os.getenv("KOBIS_API_KEY", "")


# TMDB 포스터 API 연결
try:
    TMDB_TOKEN = st.secrets["TMDB_API_KEY"]
except Exception:
    TMDB_TOKEN = os.getenv("TMDB_API_KEY", "")


@st.cache_data(ttl=86400, show_spinner=False)
def get_movie_poster(title, release_year=None):

    if not TMDB_TOKEN:
        return None

    url = "https://api.themoviedb.org/3/search/movie"

    headers = {
        "Authorization": f"Bearer {TMDB_TOKEN}",
        "accept": "application/json"
    }

    params = {
        "query": title,
        "language": "ko-KR",
        "include_adult": "false"
    }

    if release_year:
        params["primary_release_year"] = int(release_year)

    try:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=10
        )
        response.raise_for_status()

        results = response.json().get("results", [])

        if not results:
            return None

        # 제목이 정확히 일치하는 결과 우선 선택
        exact = [
            item for item in results
            if item.get("title", "").casefold() == title.casefold()
            or item.get("original_title", "").casefold() == title.casefold()
        ]

        candidates = exact if exact else results

        for item in candidates:
            poster_path = item.get("poster_path")

            if poster_path:
                return (
                    "https://image.tmdb.org/t/p/w500"
                    + poster_path
                )

        return None

    except Exception:
        return None

@st.cache_data(ttl=3600, show_spinner=False)
def get_latest_boxoffice(api_key):

    endpoint = (
        "https://www.kobis.or.kr/kobisopenapi/"
        "webservice/rest/boxoffice/"
        "searchDailyBoxOfficeList.json"
    )

    today = datetime.now(
        ZoneInfo("Asia/Seoul")
    ).date()

    errors = []

    # 최신 집계일을 찾기 위해 최근 날짜부터 최대 7일 확인
    for days_ago in range(1, 8):

        target_date = today - timedelta(days=days_ago)

        params = {
            "key": api_key,
            "targetDt": target_date.strftime("%Y%m%d")
        }

        try:
            response = requests.get(
                endpoint,
                params=params,
                timeout=15
            )
            response.raise_for_status()

            result = response.json()

            if "boxOfficeResult" not in result:
                errors.append(str(result)[:200])
                continue

            movies = result["boxOfficeResult"].get(
                "dailyBoxOfficeList", []
            )

            if movies:
                live = pd.DataFrame(movies)

                numeric_cols = [
                    "rank", "rankInten", "salesAmt",
                    "salesShare", "audiCnt", "audiAcc",
                    "scrnCnt", "showCnt"
                ]

                for col in numeric_cols:
                    live[col] = pd.to_numeric(
                        live[col], errors="coerce"
                    )

                return live, target_date.strftime("%Y-%m-%d")

        except Exception as e:
            errors.append(str(e))

    raise RuntimeError(
        "최근 7일간 박스오피스 데이터를 확인하지 못했습니다. "
        + " / ".join(errors[-2:])
    )


# ==========================================
# 4. 사이드바
# ==========================================

st.sidebar.markdown(
    "<h2 style='color:white;'>K-MOVIE</h2>",
    unsafe_allow_html=True
)

st.sidebar.caption("KOREAN FILM MARKET DASHBOARD")

st.sidebar.divider()

st.sidebar.markdown("### 분석 설정")

selected_months = st.sidebar.multiselect(
    "2025년 분석 기간",
    options=list(range(1, 13)),
    default=list(range(1, 13)),
    format_func=lambda x: f"{x}월"
)

st.sidebar.markdown("---")

st.sidebar.markdown("### 분석 안내")

st.sidebar.caption(
    "본 대시보드는 2025년 일별 박스오피스 상위 10위 "
    "데이터와 KOBIS 최신 일별 박스오피스 API를 활용합니다."
)

st.sidebar.caption(
    "2025년 분석은 매일 상위 10위에 진입한 영화에 한정됩니다."
)


# ==========================================
# 5. 메인 헤더
# ==========================================

st.markdown("""
<div class="hero">
    <div class="hero-label">KOREAN FILM INDUSTRY INSIGHT</div>
    <h1>한국 영화시장은<br>어떻게 움직이는가</h1>
    <p>
        흥행 성과, 관객 수, 상영 기회를 통해 살펴보는
        한국 영화시장의 구조
    </p>
</div>
""", unsafe_allow_html=True)


# ==========================================
# 6. 최신 박스오피스
# ==========================================

st.markdown(
    '<div class="section-title">01. TODAY\'S BOX OFFICE</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="section-desc">KOBIS 최신 일별 박스오피스 순위</div>',
    unsafe_allow_html=True
)

if API_KEY:

    try:
        with st.spinner("최신 영화 데이터를 불러오는 중입니다..."):
            live, latest_date = get_latest_boxoffice(API_KEY)

        st.caption(
            f"집계 기준일: {latest_date} · "
            f"데이터는 1시간 동안 캐시됩니다."
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "TOP 10 당일 관객 수",
            f"{int(live['audiCnt'].sum()):,}명"
        )

        c2.metric(
            "TOP 10 당일 매출액",
            f"{int(live['salesAmt'].sum()) / 100000000:.2f}억 원"
        )

        c3.metric(
            "상영 영화",
            f"{len(live)}편"
        )

        live_table = live[[
            "rank", "movieNm", "openDt",
            "audiCnt", "audiAcc", "salesAmt",
            "scrnCnt", "showCnt", "rankInten"
        ]].copy()

        live_table.columns = [
            "순위", "영화명", "개봉일",
            "당일 관객 수", "누적 관객 수",
            "당일 매출액", "스크린 수",
            "상영 횟수", "전일 대비 순위"
        ]

        st.dataframe(
            live_table,
            hide_index=True,
            use_container_width=True,
            column_config={
                "순위": st.column_config.NumberColumn(
                    format="%d위"
                ),
                "당일 관객 수": st.column_config.NumberColumn(
                    format="%d명"
                ),
                "누적 관객 수": st.column_config.NumberColumn(
                    format="%d명"
                ),
                "당일 매출액": st.column_config.NumberColumn(
                    format="%d원"
                ),
                "스크린 수": st.column_config.NumberColumn(
                    format="%d개"
                ),
                "상영 횟수": st.column_config.NumberColumn(
                    format="%d회"
                )
            }
        )

# 최신 박스오피스 포스터 카드
st.markdown("#### 현재 상영작 포스터")

poster_cols = st.columns(5)

for i, (_, row) in enumerate(
    live.sort_values("rank").iterrows()
):
    with poster_cols[i % 5]:

        year = str(row["openDt"])[:4]
        poster = get_movie_poster(
            row["movieNm"], year
        )

        if poster:
            st.image(poster, use_container_width=True)
        else:
            st.markdown("**포스터 없음**")

        st.caption(
            f"{int(row['rank'])}위 · {row['movieNm']}"
        )
        st.caption(
            f"관객 {int(row['audiCnt']):,}명"
        )

        fig_live = px.bar(
            live.sort_values("audiCnt"),
            x="audiCnt",
            y="movieNm",
            orientation="h",
            text="audiCnt",
            color="audiCnt",
            color_continuous_scale=["#A9BCE0", "#304D78"],
            labels={
                "audiCnt": "당일 관객 수",
                "movieNm": "영화"
            }
        )

        fig_live.update_layout(
            height=360,
            showlegend=False,
            coloraxis_showscale=False,
            plot_bgcolor="white",
            paper_bgcolor="white",
            margin=dict(l=10, r=20, t=20, b=20)
        )

        fig_live.update_traces(
            texttemplate="%{text:,.0f}명",
            textposition="outside"
        )

        st.plotly_chart(
            fig_live,
            use_container_width=True
        )

    except Exception as e:
        st.warning(f"최신 박스오피스 데이터를 불러오지 못했습니다: {e}")

else:
    st.warning(
        "최신 박스오피스 API를 연결하려면 "
        "Streamlit Secrets에 KOBIS_API_KEY를 등록해야 합니다."
    )


st.divider()


# ==========================================
# 7. 2025년 데이터 필터
# ==========================================

filtered = df[df["월"].isin(selected_months)].copy()

if filtered.empty:
    st.info("분석할 월을 하나 이상 선택해 주세요.")
    st.stop()


# ==========================================
# 8. 2025년 핵심 지표
# ==========================================

st.markdown(
    '<div class="section-title">02. MARKET OVERVIEW</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="section-desc">2025년 박스오피스 상위 10위 영화의 누적 현황</div>',
    unsafe_allow_html=True
)

total_audience = int(filtered["audiCnt"].sum())
total_sales = int(filtered["salesAmt"].sum())
unique_movies = filtered["movieCd"].nunique()
total_screenings = int(filtered["showCnt"].sum())

m1, m2, m3, m4 = st.columns(4)

m1.metric(
    "누적 관객 수",
    f"{total_audience:,}명"
)

m2.metric(
    "누적 매출액",
    f"{total_sales / 100000000:.1f}억 원"
)

m3.metric(
    "분석 영화 수",
    f"{unique_movies:,}편"
)

m4.metric(
    "누적 상영 횟수",
    f"{total_screenings:,}회"
)

st.caption(
    "※ 상기 수치는 선택 기간에 일별 박스오피스 TOP 10에 "
    "포함된 영화들의 일별 실적 합계입니다."
)


# ==========================================
# 9. 월별 관객 수 및 매출액
# ==========================================

st.divider()

st.markdown(
    '<div class="section-title">03. MONTHLY TREND</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="section-desc">월별 영화시장 흥행 규모의 변화</div>',
    unsafe_allow_html=True
)

monthly = (
    filtered.groupby("월", as_index=False)
    .agg(
        관객수=("audiCnt", "sum"),
        매출액=("salesAmt", "sum")
    )
)

tab1, tab2 = st.tabs(["관객 수", "매출액"])

with tab1:
    fig1 = px.bar(
        monthly,
        x="월",
        y="관객수",
        text="관객수",
        labels={"월": "월", "관객수": "관객 수"},
        color_discrete_sequence=[BLUE]
    )

    fig1.update_traces(
        texttemplate="%{text:,.0f}",
        textposition="outside"
    )

    fig1.update_layout(
        height=390,
        plot_bgcolor="white",
        paper_bgcolor="white",
        xaxis=dict(dtick=1),
        margin=dict(l=10, r=20, t=25, b=20)
    )

    st.plotly_chart(fig1, use_container_width=True)

with tab2:
    fig2 = px.line(
        monthly,
        x="월",
        y="매출액",
        markers=True,
        labels={"월": "월", "매출액": "매출액"},
        color_discrete_sequence=[CORAL]
    )

    fig2.update_traces(
        line_width=3,
        marker_size=9
    )

    fig2.update_layout(
        height=390,
        plot_bgcolor="white",
        paper_bgcolor="white",
        xaxis=dict(dtick=1),
        margin=dict(l=10, r=20, t=25, b=20)
    )

    st.plotly_chart(fig2, use_container_width=True)


# ==========================================
# 10. 영화별 흥행 순위
# ==========================================

st.divider()

st.markdown(
    '<div class="section-title">04. BOX OFFICE RANKING</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="section-desc">선택 기간 관객 수 기준 흥행 상위 영화</div>',
    unsafe_allow_html=True
)

movie_stats = (
    filtered.groupby(["movieCd", "movieNm"], as_index=False)
    .agg(
        개봉일=("openDt", "first"),
        관객수=("audiCnt", "sum"),
        매출액=("salesAmt", "sum"),
        상영횟수=("showCnt", "sum"),
        평균스크린수=("scrnCnt", "mean"),
        상위권진입일수=("date", "nunique")
    )
)

top10 = movie_stats.nlargest(10, "관객수").sort_values("관객수")

fig3 = px.bar(
    top10,
    x="관객수",
    y="movieNm",
    orientation="h",
    text="관객수",
    color="관객수",
    color_continuous_scale=["#B8C9E4", "#17233B"],
    labels={
        "관객수": "누적 관객 수",
        "movieNm": "영화"
    }
)

fig3.update_traces(
    texttemplate="%{text:,.0f}명",
    textposition="outside"
)

fig3.update_layout(
    height=480,
    coloraxis_showscale=False,
    plot_bgcolor="white",
    paper_bgcolor="white",
    margin=dict(l=10, r=30, t=20, b=20)
)

st.plotly_chart(fig3, use_container_width=True)


# 2025년 흥행 영화 포스터
st.markdown("#### 2025년 흥행 영화 TOP 10")

historical_top10 = movie_stats.nlargest(10, "관객수")

poster_cols = st.columns(5)

for i, (_, row) in enumerate(historical_top10.iterrows()):

    with poster_cols[i % 5]:

        year = str(row["개봉일"])[:4]

        poster = get_movie_poster(
            row["movieNm"], year
        )

        if poster:
            st.image(poster, use_container_width=True)
        else:
            st.markdown("**포스터 없음**")

        st.caption(
            f"{i+1}위 · {row['movieNm']}"
        )

        st.caption(
            f"관객 {int(row['관객수']):,}명"
        )

# ==========================================
# 11. 상영 기회와 흥행의 관계
# ==========================================

st.divider()

st.markdown(
    '<div class="section-title">05. SCREENING & AUDIENCE</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="section-desc">영화별 상영 횟수와 관객 수의 관계</div>',
    unsafe_allow_html=True
)

fig4 = px.scatter(
    movie_stats,
    x="상영횟수",
    y="관객수",
    size="평균스크린수",
    hover_name="movieNm",
    hover_data={
        "상영횟수": ":,",
        "관객수": ":,",
        "평균스크린수": ":.1f",
        "상위권진입일수": True
    },
    color="상위권진입일수",
    color_continuous_scale=["#A9BCE0", "#EF795D"],
    labels={
        "상영횟수": "누적 상영 횟수",
        "관객수": "누적 관객 수",
        "평균스크린수": "평균 스크린 수",
        "상위권진입일수": "TOP 10 진입 일수"
    }
)

fig4.update_layout(
    height=500,
    plot_bgcolor="white",
    paper_bgcolor="white",
    margin=dict(l=10, r=20, t=25, b=20)
)

st.plotly_chart(fig4, use_container_width=True)

st.caption(
    "주의: 상영 횟수와 관객 수의 상관관계만으로 "
    "상영 기회가 흥행의 원인이라고 단정할 수 없습니다."
)


# ==========================================
# 12. 상세 데이터
# ==========================================

st.divider()

with st.expander("영화별 상세 통계 확인"):

    detail = movie_stats.sort_values(
        "관객수", ascending=False
    ).copy()

    detail.columns = [
        "영화 코드", "영화명", "관객 수",
        "매출액", "상영 횟수",
        "평균 스크린 수", "TOP 10 진입 일수"
    ]

    st.dataframe(
        detail,
        hide_index=True,
        use_container_width=True
    )

    csv = detail.to_csv(
        index=False,
        encoding="utf-8-sig"
    )

    st.download_button(
        "분석 결과 CSV 다운로드",
        data=csv,
        file_name="movie_analysis_2025.csv",
        mime="text/csv"
    )


# ==========================================
# 13. 출처 및 안내
# ==========================================

st.markdown("""
<div class="footer">
    DATA SOURCE: KOREAN FILM COUNCIL (KOBIS)<br>
    2025 DAILY BOX OFFICE TOP 10 · KOBIS OPEN API<br>
    본 대시보드의 2025년 분석은 일별 박스오피스 상위 10위 데이터에 한정됩니다.
</div>
""", unsafe_allow_html=True)
