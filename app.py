import html
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(page_title="오늘 극장가", page_icon="🎟️", layout="wide")

GOLD, RED = "#F2B84B", "#D6333C"
WEEK = ["월", "화", "수", "목", "금", "토", "일"]
SCALE = ["rgba(242,184,75,0.10)", GOLD, RED]

# ------------------------------------------------------------------
# 스타일: 라이트/다크 모두에서 읽히도록 색을 직접 지정하지 않고
# 텍스트는 상속, 면은 반투명 회색을 사용한다.
# ------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Black+Han+Sans&family=Noto+Sans+KR:wght@400;500;700&display=swap');
:root{--surface:rgba(127,127,127,.10);--line:rgba(127,127,127,.30);--gold:#F2B84B;--red:#D6333C}
html,body,[class*="css"],.stApp{font-family:'Noto Sans KR',sans-serif}
#MainMenu,footer{visibility:hidden}
.block-container{padding-top:5rem !important;max-width:1200px}

.marquee{position:relative;border-radius:18px;padding:40px 44px 36px;color:#fff;overflow:hidden;
 background:radial-gradient(900px 300px at 85% -10%,rgba(242,184,75,.35),transparent 60%),linear-gradient(135deg,#3b0d14,#14101f 70%);
 border:2px solid var(--gold);margin-bottom:26px}
.marquee:before,.marquee:after{content:"";position:absolute;left:14px;right:14px;height:8px;
 background:radial-gradient(circle,var(--gold) 3px,transparent 3.5px) 0 0/22px 8px repeat-x}
.marquee:before{top:6px}.marquee:after{bottom:6px}
.marquee h1{font-family:'Black Han Sans',sans-serif;font-weight:400;font-size:clamp(34px,5vw,56px);line-height:1.1;margin:0 0 12px;color:#fff;letter-spacing:-1px}
.marquee p{margin:0;color:#e9d9c0;font-size:15px;max-width:560px;line-height:1.6}

.h{font-family:'Black Han Sans',sans-serif;font-size:26px;margin:34px 0 2px}
.sub{opacity:.65;font-size:13.5px;margin-bottom:16px}

.feat{display:flex;gap:26px;padding:20px;border-radius:16px;border:1px solid var(--line);background:var(--surface);flex-wrap:wrap}
.feat img,.feat .ph{width:190px;aspect-ratio:2/3;border-radius:10px;object-fit:cover;flex:none}
.feat .tx{flex:1;min-width:240px;display:flex;flex-direction:column;justify-content:center}
.feat .crown{display:inline-block;width:fit-content;background:var(--gold);color:#1a1a1a;font-weight:700;font-size:12px;padding:3px 10px;border-radius:99px}
.feat .t{font-family:'Black Han Sans',sans-serif;font-size:clamp(28px,4vw,44px);margin:10px 0 14px;line-height:1.15}
.stats{display:flex;gap:28px;flex-wrap:wrap}
.stats div b{display:block;font-size:24px;font-weight:700}
.stats div span{font-size:12px;opacity:.65}

.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:16px}
.stub{position:relative;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--surface)}
.stub img,.ph{width:100%;aspect-ratio:2/3;object-fit:cover;display:block}
.ph{display:flex;align-items:center;justify-content:center;text-align:center;padding:14px;font-family:'Black Han Sans',sans-serif;
 font-size:18px;color:#fff;background:repeating-linear-gradient(45deg,#3b0d14,#3b0d14 10px,#2a0b11 10px,#2a0b11 20px)}
.stub .no{position:absolute;top:0;left:0;background:var(--red);color:#fff;font-family:'Black Han Sans',sans-serif;
 font-size:20px;padding:4px 12px 6px;border-bottom-right-radius:12px}
.stub .info{position:relative;padding:12px 12px 10px;border-top:2px dashed var(--line)}
.stub .info:before,.stub .info:after{content:"";position:absolute;top:-9px;width:16px;height:16px;border-radius:50%;background:var(--bg,#fff);border:1px solid var(--line)}
.stub .info:before{left:-9px}.stub .info:after{right:-9px}
.stub b{display:block;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.stub span{font-size:12px;opacity:.7}
.up{color:#2ea44f}.down{color:var(--red)}.new{color:var(--gold)}

div[data-testid="stMetric"]{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 18px}
button[role="tab"]{font-weight:700}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------
# 유틸
# ------------------------------------------------------------------
def secret(name):
    try:
        v = st.secrets[name]
    except Exception:
        v = os.getenv(name, "")
    return str(v).strip().strip('"').strip("'")


API_KEY = secret("KOBIS_API_KEY")
TMDB_KEY = secret("TMDB_API_KEY")


def esc(x):
    return html.escape(str(x))


def show_df(d):
    try:
        st.dataframe(d, hide_index=True, width="stretch")
    except TypeError:
        st.dataframe(d, hide_index=True, use_container_width=True)


def style(fig, h=380):
    fig.update_layout(
        height=h, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=20, t=20, b=10), coloraxis_showscale=False,
    )
    return fig


# ------------------------------------------------------------------
# 포스터 (TMDB)
#  - v3 API 키(짧은 문자열)와 v4 읽기 토큰(eyJ...)을 모두 지원
#  - 오류는 캐시하지 않고, 포스터가 없는 경우만 캐시
# ------------------------------------------------------------------
@st.cache_data(ttl=86400, show_spinner=False)
def _find_poster(title, year, key):
    def call(**extra):
        headers = {"accept": "application/json"}
        params = {"query": title, "language": "ko-KR", "include_adult": "false", **extra}
        if key.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {key}"
        else:
            params["api_key"] = key
        r = requests.get("https://api.themoviedb.org/3/search/movie",
                         headers=headers, params=params, timeout=10)
        r.raise_for_status()
        return r.json().get("results", [])

    attempts = [{"primary_release_year": year}] if year else []
    attempts.append({})
    for extra in attempts:
        found = [x for x in call(**extra) if x.get("poster_path")]
        if found:
            t = title.replace(" ", "").casefold()
            found.sort(key=lambda x: (x.get("title", "").replace(" ", "").casefold() != t,
                                      -x.get("popularity", 0)))
            return "https://image.tmdb.org/t/p/w500" + found[0]["poster_path"]
    return ""


def poster(title, open_dt=""):
    if not TMDB_KEY:
        return ""
    year = str(open_dt)[:4]
    year = year if year.isdigit() else ""
    try:
        return _find_poster(title, year, TMDB_KEY)
    except Exception as e:
        st.session_state["tmdb_err"] = str(e).replace(TMDB_KEY, "***")[:160]
        return ""


def img_tag(title, open_dt=""):
    url = poster(title, open_dt)
    if url:
        return f'<img src="{url}" alt="{esc(title)}" loading="lazy">'
    return f'<div class="ph">{esc(title)}</div>'


def stub(rank, title, open_dt, line):
    return (f'<div class="stub"><div class="no">{rank}</div>{img_tag(title, open_dt)}'
            f'<div class="info"><b>{esc(title)}</b><span>{line}</span></div></div>')


def grid(cards):
    st.markdown(f'<div class="grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def heading(title, desc):
    st.markdown(f'<div class="h">{title}</div><div class="sub">{desc}</div>', unsafe_allow_html=True)


# ------------------------------------------------------------------
# 데이터
# ------------------------------------------------------------------
@st.cache_data
def load_historical_data():
    data = pd.read_csv("movie_data_2025.csv")
    raw = data["date"].astype(str).str.replace(r"\D", "", regex=True).str[:8]
    data["date"] = pd.to_datetime(raw, format="%Y%m%d", errors="coerce")
    data = data.dropna(subset=["date"]).copy()
    for col in ["rank", "salesAmt", "salesShare", "audiCnt", "audiAcc", "scrnCnt", "showCnt"]:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data["월"] = data["date"].dt.month
    data["요일"] = data["date"].dt.dayofweek
    return data


@st.cache_data(ttl=3600, show_spinner=False)
def get_latest_boxoffice(api_key):
    endpoint = ("https://www.kobis.or.kr/kobisopenapi/"
                "webservice/rest/boxoffice/searchDailyBoxOfficeList.json")
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    errors = []
    for days_ago in range(1, 8):
        target_date = today - timedelta(days=days_ago)
        params = {"key": api_key, "targetDt": target_date.strftime("%Y%m%d")}
        try:
            response = requests.get(endpoint, params=params, timeout=15)
            response.raise_for_status()
            result = response.json()
            if "boxOfficeResult" not in result:
                errors.append(str(result)[:200])
                continue
            movies = result["boxOfficeResult"].get("dailyBoxOfficeList", [])
            if movies:
                live = pd.DataFrame(movies)
                for col in ["rank", "rankInten", "salesAmt", "salesShare", "audiCnt",
                            "audiAcc", "scrnCnt", "showCnt", "audiChange"]:
                    if col in live:
                        live[col] = pd.to_numeric(live[col], errors="coerce")
                return live, target_date.strftime("%Y-%m-%d")
        except Exception as e:
            errors.append(str(e))
    raise RuntimeError("최근 7일간 박스오피스 데이터를 확인하지 못했습니다. " + " / ".join(errors[-2:]))


try:
    df = load_historical_data()
except FileNotFoundError:
    st.error("movie_data_2025.csv 파일을 app.py와 같은 폴더에 넣어 주세요.")
    st.stop()

# ------------------------------------------------------------------
# 사이드바
# ------------------------------------------------------------------
st.sidebar.markdown("### 🎟️ 오늘 극장가")
m_from, m_to = st.sidebar.select_slider(
    "2025년 분석 기간", options=list(range(1, 13)), value=(1, 12),
    format_func=lambda x: f"{x}월")
st.sidebar.caption("2025년 분석은 매일 박스오피스 10위 안에 든 영화만 대상으로 합니다.")
st.sidebar.divider()
st.sidebar.caption(f"KOBIS 연결: {'완료' if API_KEY else '키 없음'}")
st.sidebar.caption(f"TMDB 포스터 연결: {'완료' if TMDB_KEY else '키 없음'}")

filtered = df[df["월"].between(m_from, m_to)].copy()
if filtered.empty:
    st.info("선택한 기간에 데이터가 없습니다.")
    st.caption(f"불러온 행 수: {len(df):,}개")
    if len(df):
        st.caption(f"데이터의 날짜 범위: {df['date'].min():%Y-%m-%d} ~ {df['date'].max():%Y-%m-%d}")
    else:
        st.caption("날짜를 해석할 수 있는 행이 없습니다. CSV의 date 컬럼 형식을 확인해 주세요.")
    st.stop()

# ------------------------------------------------------------------
# 헤더
# ------------------------------------------------------------------
st.markdown("""
<div class="marquee">
  <h1>오늘, 사람들은<br>어떤 영화를 봤을까</h1>
  <p>어제의 박스오피스부터 한 해의 흥행 흐름까지. 관객이 몰린 날, 몰린 영화, 그리고 그 뒤의 상영 기회를 한 화면에서 살펴봅니다.</p>
</div>
""", unsafe_allow_html=True)

tab_today, tab_flow, tab_hit, tab_find = st.tabs(
    ["🎞️ 어제의 박스오피스", "📅 한 해의 흐름", "🏆 흥행작 해부", "🔍 영화 하나 파고들기"])

# ------------------------------------------------------------------
# 탭 1: 최신 박스오피스
# ------------------------------------------------------------------
with tab_today:
    if not API_KEY:
        st.warning("Streamlit Secrets에 KOBIS_API_KEY를 등록하면 최신 순위가 표시됩니다.")
    else:
        try:
            with st.spinner("최신 순위를 불러오는 중입니다"):
                live, latest = get_latest_boxoffice(API_KEY)
        except Exception as e:
            st.warning(f"최신 박스오피스를 불러오지 못했습니다: {e}")
        else:
            live = live.sort_values("rank").reset_index(drop=True)
            top = live.iloc[0]
            try:
                days = (pd.to_datetime(latest) - pd.to_datetime(top["openDt"])).days + 1
                day_txt = f"개봉 {days}일째"
            except Exception:
                day_txt = "개봉일 미상"

            st.markdown(
                f'<div class="feat">{img_tag(top["movieNm"], top["openDt"])}'
                f'<div class="tx"><span class="crown">{esc(latest)} 1위</span>'
                f'<div class="t">{esc(top["movieNm"])}</div>'
                f'<div class="stats">'
                f'<div><b>{int(top["audiCnt"]):,}명</b><span>하루 관객</span></div>'
                f'<div><b>{int(top["audiAcc"]):,}명</b><span>누적 관객</span></div>'
                f'<div><b>{int(top["scrnCnt"]):,}개</b><span>스크린</span></div>'
                f'<div><b>{day_txt}</b><span>{esc(top["openDt"])} 개봉</span></div>'
                f'</div></div></div>', unsafe_allow_html=True)

            c1, c2, c3 = st.columns(3)
            c1.metric("10위권 하루 관객", f"{int(live['audiCnt'].sum()):,}명")
            c2.metric("10위권 하루 매출", f"{live['salesAmt'].sum() / 1e8:.1f}억 원")
            c3.metric("1위의 관객 점유", f"{top['audiCnt'] / live['audiCnt'].sum():.0%}")

            heading("2위부터 10위까지", "순위 옆 표시는 전날 대비 변동입니다.")
            cards = []
            for _, r in live.iloc[1:].iterrows():
                if str(r.get("rankOldAndNew")) == "NEW":
                    mv = '<span class="new">신작 진입</span>'
                elif r["rankInten"] > 0:
                    mv = f'<span class="up">▲ {int(r["rankInten"])}</span>'
                elif r["rankInten"] < 0:
                    mv = f'<span class="down">▼ {abs(int(r["rankInten"]))}</span>'
                else:
                    mv = "변동 없음"
                cards.append(stub(int(r["rank"]), r["movieNm"], r["openDt"],
                                  f'{int(r["audiCnt"]):,}명<br>{mv}'))
            grid(cards)

            heading("관객을 나눠 가진 모양", "면적이 클수록 하루 관객이 많습니다.")
            fig = px.treemap(live, path=[px.Constant("10위권"), "movieNm"], values="audiCnt",
                             color="audiCnt", color_continuous_scale=SCALE)
            fig.update_traces(texttemplate="<b>%{label}</b><br>%{value:,}명",
                              marker_line_color="rgba(127,127,127,.4)")
            st.plotly_chart(style(fig, 420))

# ------------------------------------------------------------------
# 탭 2: 시장 흐름
# ------------------------------------------------------------------
with tab_flow:
    total_a = int(filtered["audiCnt"].sum())
    total_s = int(filtered["salesAmt"].sum())
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("관객 수", f"{total_a:,}명")
    k2.metric("매출액", f"{total_s / 1e8:,.0f}억 원")
    k3.metric("평균 티켓 가격", f"{total_s / total_a:,.0f}원")
    k4.metric("분석 영화", f"{filtered['movieCd'].nunique()}편")
    st.caption("선택 기간 동안 일별 10위권에 든 영화들의 실적 합계입니다.")

    daily = filtered.groupby("date", as_index=False).agg(관객=("audiCnt", "sum"), 요일=("요일", "first"))
    start = daily["date"].min() - pd.Timedelta(days=int(daily["date"].min().weekday()))
    daily["주"] = (daily["date"] - start).dt.days // 7
    pivot = daily.pivot_table(index="요일", columns="주", values="관객", aggfunc="sum").reindex(range(7))
    labels = [(start + pd.Timedelta(weeks=int(w))).strftime("%m/%d") for w in pivot.columns]

    heading("관객이 몰린 날", "칸 하나가 하루입니다. 진할수록 10위권 관객 합계가 큽니다.")
    hm = go.Figure(go.Heatmap(
        z=pivot.values, x=labels, y=WEEK, colorscale=SCALE, xgap=3, ygap=3, showscale=False,
        hovertemplate="%{x} 주 시작 %{y}요일<br>%{z:,.0f}명<extra></extra>"))
    hm.update_yaxes(autorange="reversed")
    st.plotly_chart(style(hm, 300))

    a, b = st.columns(2)
    with a:
        heading("월별 관객", "")
        monthly = filtered.groupby("월", as_index=False).agg(관객=("audiCnt", "sum"), 매출=("salesAmt", "sum"))
        monthly["티켓가"] = monthly["매출"] / monthly["관객"]
        f = px.bar(monthly, x="월", y="관객", color="관객", color_continuous_scale=SCALE)
        f.update_xaxes(dtick=1)
        st.plotly_chart(style(f, 320))
    with b:
        heading("요일별 평균 관객", "")
        wk = daily.groupby("요일", as_index=False)["관객"].mean()
        wk["요일명"] = wk["요일"].map(lambda i: WEEK[i])
        f = px.bar(wk, x="요일명", y="관객", color="관객", color_continuous_scale=SCALE)
        st.plotly_chart(style(f, 320))

    heading("티켓 한 장의 평균 가격", "할인 행사나 특별관 비중에 따라 달라집니다.")
    f = px.line(monthly, x="월", y="티켓가", markers=True, color_discrete_sequence=[RED])
    f.update_traces(line_width=3, marker_size=9)
    f.update_xaxes(dtick=1)
    st.plotly_chart(style(f, 300))

# ------------------------------------------------------------------
# 영화별 집계
# ------------------------------------------------------------------
movie_stats = (
    filtered.groupby(["movieCd", "movieNm"], as_index=False)
    .agg(개봉일=("openDt", "first"), 관객수=("audiCnt", "sum"), 매출액=("salesAmt", "sum"),
         상영횟수=("showCnt", "sum"), 평균스크린수=("scrnCnt", "mean"), TOP10일수=("date", "nunique"),
         최고순위=("rank", "min"))
)
movie_stats["회당관객"] = movie_stats["관객수"] / movie_stats["상영횟수"].replace(0, pd.NA)
ranked = movie_stats.sort_values("관객수", ascending=False).reset_index(drop=True)

# ------------------------------------------------------------------
# 탭 3: 흥행작
# ------------------------------------------------------------------
with tab_hit:
    top10 = ranked.head(10)
    share3 = top10["관객수"].head(3).sum() / ranked["관객수"].sum()
    heading("기간 내 흥행 TOP 10", f"상위 3편이 분석 대상 전체 관객의 {share3:.0%}를 가져갔습니다.")
    grid([stub(i + 1, r["movieNm"], r["개봉일"], f'{int(r["관객수"]):,}명')
          for i, r in top10.iterrows()])

    heading("상영 기회와 관객", "버블이 클수록 스크린이 많았고, 붉을수록 상영 한 회당 관객이 많았습니다.")
    sc = ranked.copy()
    sc["이름"] = [n if i < 8 else "" for i, n in enumerate(sc["movieNm"])]
    f = px.scatter(sc, x="상영횟수", y="관객수", size="평균스크린수", color="회당관객", text="이름",
                   hover_name="movieNm", color_continuous_scale=SCALE,
                   hover_data={"이름": False, "상영횟수": ":,", "관객수": ":,", "회당관객": ":.1f"})
    f.update_traces(textposition="top center")
    st.plotly_chart(style(f, 480))
    st.caption("상영 횟수와 관객 수가 함께 움직이더라도 상영 기회가 흥행의 원인이라고 단정할 수는 없습니다. "
               "흥행하는 영화에 상영관이 더 배정되는 반대 방향의 영향도 있기 때문입니다.")

    f = px.bar(top10.sort_values("회당관객"), x="회당관객", y="movieNm", orientation="h",
               color="회당관객", color_continuous_scale=SCALE,
               labels={"회당관객": "상영 1회당 관객(명)", "movieNm": ""})
    heading("한 회차를 가장 알차게 채운 영화", "TOP 10 중 상영 1회당 관객이 많은 순서입니다.")
    st.plotly_chart(style(f, 400))

# ------------------------------------------------------------------
# 탭 4: 영화 탐색기
# ------------------------------------------------------------------
with tab_find:
    names = dict(zip(ranked["movieCd"], ranked["movieNm"]))
    code = st.selectbox("영화 선택", list(names), format_func=lambda c: names[c])
    row = ranked[ranked["movieCd"] == code].iloc[0]
    sub = filtered[filtered["movieCd"] == code].sort_values("date")

    l, r = st.columns([1, 3])
    with l:
        st.markdown(f'<div class="stub">{img_tag(row["movieNm"], row["개봉일"])}</div>', unsafe_allow_html=True)
    with r:
        x1, x2, x3, x4 = st.columns(4)
        x1.metric("관객 수", f"{int(row['관객수']):,}명")
        x2.metric("최고 순위", f"{int(row['최고순위'])}위")
        x3.metric("10위권 일수", f"{int(row['TOP10일수'])}일")
        x4.metric("개봉일", str(row["개봉일"]))
        f = px.area(sub, x="date", y="audiCnt", labels={"date": "", "audiCnt": "하루 관객"},
                    color_discrete_sequence=[GOLD])
        st.plotly_chart(style(f, 260))

    heading("순위 궤적", "위로 갈수록 높은 순위입니다.")
    f = go.Figure(go.Scatter(x=sub["date"], y=sub["rank"], mode="lines+markers",
                             line=dict(color=RED, width=3, shape="hv"), marker=dict(size=7),
                             hovertemplate="%{x|%m/%d} %{y}위<extra></extra>"))
    f.update_yaxes(range=[10.5, 0.5], dtick=1)
    st.plotly_chart(style(f, 280))

    with st.expander("전체 영화 표와 CSV 내려받기"):
        detail = ranked.rename(columns={"movieCd": "영화 코드", "movieNm": "영화명"})
        show_df(detail)
        st.download_button("CSV 내려받기", detail.to_csv(index=False, encoding="utf-8-sig"),
                           file_name="movie_analysis_2025.csv", mime="text/csv")

st.caption("출처: 영화진흥위원회 KOBIS 일별 박스오피스, 포스터 TMDB. 2025년 분석은 일별 10위권 영화에 한정됩니다.")

if st.session_state.get("tmdb_err"):
    st.sidebar.warning(f"포스터 불러오기 오류: {st.session_state['tmdb_err']}")
