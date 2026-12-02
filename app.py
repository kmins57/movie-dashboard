"""극장은 그대로, 관객은 반토막 - 코로나 이후 한국 영화시장 침체 분석 대시보드
데이터: KOBIS 주간 박스오피스 TOP10(2016~), 영화진흥위원회 전국극장조사·영화산업 결산,
        질병관리청 확진환자 발생현황, 통계청 CPI, 방송통계포털 OTT 이용률
'코로나 이전' 기준 = 2016~2019년(연도별) 또는 2016.1~2020.2(주간 구간 평균)
"""
from datetime import timedelta
from pathlib import Path

import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(page_title="극장은 그대로, 관객은 반토막", page_icon="🎬", layout="wide",
                   initial_sidebar_state="collapsed")

RED, PINK, LPINK, GRAY, DARK = "#FF2B3A", "#FF8D99", "#FFD0D5", "#8A8F98", "#2B2D33"
DATA = Path(__file__).parent / "data"

st.markdown("""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.css');
html, body, [class*="css"], .stApp, button, input, textarea { font-family: 'Pretendard', sans-serif !important; }
[data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none; }
.block-container { padding-top: 1.6rem; max-width: 1180px; }
h1 { font-weight: 800; letter-spacing: -0.02em; color: #2B2D33; }
.sub { color: #666; font-size: 1.02rem; margin: -0.4rem 0 1rem 0; }
.kpi { background: #FFF3F4; border-radius: 16px; padding: 18px 20px 16px 20px; }
.kpi .v { display:block; font-size: 2.5rem; font-weight: 800; color: #FF2B3A; line-height: 1.1; letter-spacing: -0.02em; }
.kpi .l { display:block; font-size: 1.05rem; font-weight: 700; color: #2B2D33; margin-top: 6px; }
.kpi .s { display:block; font-size: .9rem; color: #666; margin-top: 2px; }
.note { font-size: .82rem; color: #777; margin-top: -.3rem; }
.stTabs [data-baseweb="tab"] { font-weight: 700; font-size: 1.02rem; }
.stTabs [aria-selected="true"] { color: #FF2B3A !important; }
</style>
""", unsafe_allow_html=True)


def md(text, unsafe_allow_html=True):
    """굵은 글씨(**)는 한글 조사가 붙으면 마크다운이 해석하지 못하므로 <b>로 바꾸고, ~는 취소선으로 오해되지 않게 엔티티로 바꿉니다."""
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text, flags=re.S).replace("~", "&#126;")
    st.markdown(text, unsafe_allow_html=True)


@st.cache_data
def load():
    w = pd.read_csv(DATA / "weekly.csv", parse_dates=["date"]).set_index("date")
    y = pd.read_csv(DATA / "yearly.csv").set_index("year")
    h = pd.read_csv(DATA / "hikes.csv", parse_dates=["date"])
    m = pd.read_csv(DATA / "movies.csv", parse_dates=["date"])
    return w, y, h, m


wk, yr, hikes, movies = load()
PRE = yr.loc[2016:2019].mean()          # 코로나 이전(2016~2019) 연평균
CUT = pd.Timestamp("2022-04-18")

SEG_NAMES = ["코로나 이전", "직격", "회복 중", "반짝 회복", "정체"]


@st.cache_data
def find_segments(sales: pd.Series, n_splits: int = 4, minseg: int = 8):
    """주간 매출(로그)의 평균 수준이 바뀌는 지점을 이진 분할로 n_splits번 찾아 구간으로 돌려줍니다."""
    x = np.log(sales.values)
    idx = sales.index

    def best(lo, hi):
        res = None
        for k in range(lo + minseg, hi - minseg):
            sse = ((x[lo:k] - x[lo:k].mean()) ** 2).sum() + ((x[k:hi] - x[k:hi].mean()) ** 2).sum()
            if res is None or sse < res[0]:
                res = (sse, k)
        return res

    segs, cps = [(0, len(x))], []
    for _ in range(n_splits):
        cand = []
        for lo, hi in segs:
            r = best(lo, hi)
            if r:
                cand.append((((x[lo:hi] - x[lo:hi].mean()) ** 2).sum() - r[0], r[1], lo, hi))
        if not cand:
            break
        _, k, lo, hi = max(cand)
        cps.append(k)
        segs.remove((lo, hi))
        segs += [(lo, k), (k, hi)]
    bounds = [0] + sorted(cps) + [len(x)]
    return [(idx[a], idx[b - 1]) for a, b in zip(bounds[:-1], bounds[1:])]


_found = find_segments(wk.sales_eok)
SEGMENTS = [(a, b, SEG_NAMES[i] if len(_found) == len(SEG_NAMES) else f"구간{i + 1}") for i, (a, b) in enumerate(_found)]
NETFLIX = {"광고형": 7000, "스탠다드": 13500, "프리미엄": 17000}   # 월 구독료(원), 월정액연구소 2026.8.11 기준
MIN_WAGE = {2016: 6030, 2017: 6470, 2018: 7530, 2019: 8350, 2020: 8590, 2021: 8720, 2022: 9160, 2023: 9620, 2024: 9860, 2025: 10030}  # 최저임금위원회, 시간당(원)
PHASES = [("2020-02-09", "2020-05-05", "코로나 확산 초기"), ("2020-05-06", "2020-08-15", "생활 속 거리두기"),
          ("2020-08-16", "2020-10-11", "거리두기 2~2.5단계"), ("2020-10-12", "2020-11-18", "거리두기 1단계"),
          ("2020-11-19", "2021-02-14", "거리두기 1.5~2.5단계·연말 특별방역"), ("2021-02-15", "2021-07-11", "거리두기 2단계·1.5단계"),
          ("2021-07-12", "2021-10-31", "수도권 4단계"), ("2021-11-01", "2021-12-05", "단계적 일상회복"),
          ("2021-12-06", "2022-02-18", "방역패스·영화관 22시 제한"), ("2022-02-19", "2022-04-17", "영화관 시간제한 완화"),
          ("2022-04-18", "2099-12-31", "거리두기 전면 해제")]
MOMENTS = {"직접 고르기": None, "코로나 확산 직후 (2020.3)": "2020-03-01", "거리두기 해제 직후 「범죄도시2」 (2022.5)": "2022-05-29",
           "재확산 속 반짝 회복 (2022.8)": "2022-08-07", "정체기의 대작 「파묘」 (2024.3)": "2024-03-03", "가장 최근 주": "last"}
EVENTS = [("2020-02-09", "코로나19 확산"), ("2021-07-12", "수도권 4단계"), ("2022-04-18", "거리두기 전면 해제")]


def base_layout(fig, height=430, title=None):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=100 if title else 60, b=10),
                      paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(family="Pretendard, sans-serif", size=13, color=DARK),
                      legend=dict(orientation="h", yanchor="bottom", y=1.03, x=0),
                      title=dict(text=title, x=0, y=0.98, yref="container", yanchor="top", font=dict(size=16)))
    fig.update_xaxes(showgrid=False, linecolor="#DDD")
    fig.update_yaxes(gridcolor="#EEE", zeroline=False, tickformat=",")
    return fig


def vline(fig, x, label):
    fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=1, yref="paper", line=dict(color=GRAY, width=1, dash="dot"))
    fig.add_annotation(x=x, y=1, yref="paper", text=label, showarrow=False, textangle=-90,
                       xanchor="right", yanchor="top", font=dict(size=11, color="#666"))


def kpi(col, label, value, sub=""):
    col.markdown(f'<div class="kpi"><span class="v">{value}</span><span class="l">{label}</span><span class="s">{sub}</span></div>'.replace("~", "&#126;"),
                 unsafe_allow_html=True)


seg = {n: wk.loc[a:b, "sales_eok"].mean() for a, b, n in SEGMENTS}
START_COVID, START_STALL = SEGMENTS[1][0], SEGMENTS[4][0]
ratio_now = seg["정체"] / seg["코로나 이전"] * 100

st.title("🎬 극장은 그대로, 관객은 반토막")
md('<div class="sub">코로나가 끝난 지 4년, 한국 영화관객은 왜 코로나 이전의 절반일까? '
            '언제 무너졌는지 찾고, 가격·감염병·스크린 몰아주기·공급·OTT를 하나씩 확인합니다.</div>', unsafe_allow_html=True)

p25 = yr.loc[2025]
fee_pre, fee_now = int(hikes.iloc[1].주말), int(hikes.iloc[-1].주말)      # 코로나 이전(2018.4~) 주말 정가 → 현재 주말 정가
k = st.columns(4)
kpi(k[0], "전국 스크린 수", f"{p25.스크린수:,.0f}개", f"코로나 이전 평균 {PRE.스크린수:,.0f}개")
kpi(k[1], "연 관객 수", f"{p25.관객만 / PRE.관객만 * 100:,.0f}%", "2025년, 코로나 이전 평균 대비")
kpi(k[2], f"주간 매출 ({START_STALL.year}.{START_STALL.month} 이후)", f"{ratio_now:,.0f}%", "코로나 이전 대비")
kpi(k[3], "주말 일반 관람 정가", f"{(fee_now / fee_pre - 1) * 100:+.0f}%", f"{fee_pre:,}원 → {fee_now:,}원")
md('<div class="note" style="margin-top:1.4rem;">코로나 이전 = 연간 지표는 2016~2019년 평균, 주간 매출은 2016년 1월~2020년 2월 평균입니다.</div>')
st.write("")

tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(["① 관객은 언제 무너졌나", "② 관람료는 부담이 됐나", "③ 감염병으로 설명되나",
                                              "④ 스크린은 그대로인가", "⑤ 한국 영화 vs 외국 영화", "⑥ 공급과 OTT", "⑦ 소비자는 뭐라고 하나"])

# ------------------------------------------------------------------ ① 이변
with tab1:
    md("#### 연간 관객 수")
    cols_y = [PINK if i < 2020 else (LPINK if i < 2022 else RED) for i in yr.index]
    fig = go.Figure(go.Bar(x=yr.index.astype(str), y=yr.관객만, marker_color=cols_y,
                           text=[f"{v:,.0f}" for v in yr.관객만], textposition="outside", name="연 관객(만 명)"))
    fig.add_shape(type="line", xref="paper", x0=0, x1=1, y0=PRE.관객만, y1=PRE.관객만, line=dict(color=DARK, width=1.4, dash="dash"))
    fig.add_annotation(xref="paper", x=1, y=PRE.관객만, text=f"코로나 이전 평균 {PRE.관객만:,.0f}만 명", showarrow=False,
                       xanchor="right", yshift=12, font=dict(size=11, color=DARK))
    base_layout(fig, 380, "연간 관객 수(만 명) · 분홍 = 코로나 이전, 연분홍 = 2020~2021년, 빨강 = 2022년 이후")
    fig.update_yaxes(range=[0, PRE.관객만 * 1.18])
    st.plotly_chart(fig, use_container_width=True)
    best_after = yr.loc[2022:2025, "관객만"].idxmax()
    md(
        f"- 2025년 관객은 {p25.관객만:,.0f}만 명으로 코로나 이전 평균({PRE.관객만:,.0f}만 명)의 **{p25.관객만/PRE.관객만*100:.0f}%**입니다.\n"
        f"- 코로나 이후 가장 많이 회복한 해는 {best_after}년({yr.loc[best_after,'관객만']:,.0f}만 명, 코로나 이전의 {yr.loc[best_after,'관객만']/PRE.관객만*100:.0f}%)이었고, "
        f"그 뒤 다시 줄어 2025년에는 한 번 더 내려갔습니다. 일시적 회복 지연이 아니라 회복이 이어지지 못한 것입니다.")

    md("#### 그 주에는 무슨 일이 있었나 (그래프의 선을 클릭하거나 슬라이더로 시점을 골라 보세요)")
    st.session_state.setdefault("wk_pick", pd.Timestamp("2022-05-29").date())
    ev = st.session_state.get("wk_chart")                       # 직전 실행에서 그래프를 클릭했다면 그 주로 이동
    try:
        pts = ev["selection"]["points"] if ev else []
    except Exception:
        pts = []
    if pts:
        clicked = pd.Timestamp(pts[0]["x"]).normalize()
        if st.session_state.get("last_click") != clicked:
            st.session_state["last_click"] = clicked
            st.session_state["wk_pick"] = wk.index[wk.index.get_indexer([clicked], method="nearest")[0]].date()

    def _go_moment():
        v = MOMENTS[st.session_state["mom"]]
        st.session_state["wk_pick"] = wk.index.max().date() if v == "last" else pd.Timestamp(v).date()

    st.radio("바로 가기", [m_ for m_ in MOMENTS if MOMENTS[m_] is not None], horizontal=True, index=None, key="mom", on_change=_go_moment)
    pick = st.slider("주 선택(해당 주의 마지막 날 기준)", min_value=wk.index.min().date(), max_value=wk.index.max().date(),
                     step=timedelta(days=7), format="YYYY.MM.DD", key="wk_pick")
    sel_d = wk.index[wk.index.get_indexer([pd.Timestamp(pick)], method="nearest")[0]]
    row = wk.loc[sel_d]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=wk.index, y=wk.sales_eok, mode="lines+markers", name="주간 시장 매출(억 원, 추정)", line=dict(color=RED, width=2),
                             marker=dict(size=5, color=RED), hovertemplate="%{x|%Y.%m.%d} 주 · %{y:,.0f}억 원<extra></extra>"))
    for a_, b_, name in SEGMENTS:
        sg = wk.loc[a_:b_, "sales_eok"]
        fig.add_shape(type="line", x0=a_, x1=b_, y0=sg.mean(), y1=sg.mean(), line=dict(color=DARK, width=1.6, dash="dash"))
        fig.add_annotation(x=a_ + (b_ - a_) / 2, y=sg.mean(), text=f"{name} {sg.mean():,.0f}억", showarrow=False, yshift=14, font=dict(size=11, color=DARK))
    fig.add_shape(type="line", x0=sel_d, x1=sel_d, y0=0, y1=1, yref="paper", line=dict(color=DARK, width=2))
    fig.add_trace(go.Scatter(x=[sel_d], y=[row.sales_eok], mode="markers", name="선택한 주", marker=dict(color=DARK, size=13, line=dict(color="white", width=2))))
    base_layout(fig, 450, "주간 시장 매출(억 원, 추정)")
    fig.update_layout(hovermode="closest", clickmode="event+select")
    st.plotly_chart(fig, use_container_width=True, key="wk_chart", on_select="rerun", selection_mode="points")

    phase = "코로나 이전" if sel_d < pd.Timestamp(PHASES[0][0]) else next(n for a_, b_, n in PHASES if pd.Timestamp(a_) <= sel_d <= pd.Timestamp(b_))
    covid_known = pd.Timestamp("2020-01-26") <= sel_d <= pd.Timestamp("2023-09-03")
    fee_row = hikes[hikes.date <= sel_d]
    fee_row = fee_row.iloc[-1] if len(fee_row) else hikes.iloc[0]
    c = st.columns(4)
    kpi(c[0], f"{(sel_d - pd.Timedelta(days=6)):%Y.%m.%d} ~ {sel_d:%m.%d} 시장 매출", f"{row.sales_eok:,.0f}억 원")
    kpi(c[1], "코로나 이전 같은 주 대비", f"{row.vs_base:,.0f}%" if row.vs_base == row.vs_base else "-")
    kpi(c[2], "그 주 확진자", f"{row.cases:,.0f}명" if covid_known else ("코로나 이전" if sel_d < pd.Timestamp("2020-01-26") else "자료 없음"))
    kpi(c[3], "방역 상황", phase)
    st.write("")
    top3 = movies[(movies.date == sel_d) & (movies["rank"] <= 3)].sort_values("rank")
    if len(top3):
        t = top3.iloc[0]
        st.dataframe(pd.DataFrame({"순위": top3["rank"].astype(int), "영화": top3.movieNm, "상영 스크린 수": top3.scrnCnt.map("{:,.0f}개".format),
                                   "그 주 매출": top3.sales_eok.map("{:,.0f}억 원".format), "시장 매출 점유": top3.salesShare.map("{:.0f}%".format)}),
                     hide_index=True, use_container_width=True)
        md(f"이 주 1위는 **「{t.movieNm}」**로, 시장 매출의 **{t.salesShare:.0f}%**({t.sales_eok:,.0f}억 원)를 차지했습니다. "
                    f"이때 주말 일반 관람 정가는 {int(fee_row.주말):,}원이었습니다. "
                    "시점을 옮기며 1위 영화의 점유와 시장 매출이 같이 움직이는 모습을 보세요. 정체기에는 대작이 있는 주만 매출이 올라갑니다(탭 ⑥).")

    md(
        f"**주간 매출은 두 번 크게 꺾였습니다.**\n\n"
        f"- **{START_COVID.year}년 {START_COVID.month}월 (코로나 시작):** 주평균 매출이 {seg['코로나 이전']:,.0f}억 원에서 {seg['직격']:,.0f}억 원으로 급락했습니다.\n"
        f"- **{START_STALL.year}년 {START_STALL.month}월 이후 (회복이 멈춤):** {seg['반짝 회복']:,.0f}억 원까지 올랐다가 다시 내려와, "
        f"그 뒤로는 주평균 {seg['정체']:,.0f}억 원(코로나 이전의 {ratio_now:,.0f}%)에 머물러 있습니다.")
    md('<div class="note">시장 매출은 KOBIS 주간 TOP10 매출 ÷ TOP10 매출 점유율로 추정한 값입니다. '
                '점선과 숫자는 주간 매출의 평균 수준이 바뀐 곳을 통계적으로 찾아(이진 분할 변화점 탐지, 로그 매출) 나눈 구간별 주평균입니다.</div>',
                unsafe_allow_html=True)
    with st.expander("추정 매출이 공식 통계와 얼마나 다른가"):
        est = wk.groupby(wk.index.year).sales_eok.sum().loc[2016:2025]
        chk = pd.DataFrame({"주간 합계로 추정(억 원)": est.round(0), "영진위 공식(억 원)": yr.매출억,
                            "차이(%)": ((est / yr.매출억 - 1) * 100).round(1)})
        chk.index.name = "연도"
        st.dataframe(chk.style.format({"주간 합계로 추정(억 원)": "{:,.0f}", "영진위 공식(억 원)": "{:,.0f}", "차이(%)": "{:+.1f}"}), use_container_width=True)
        st.caption(f"연간 합계 기준 차이는 최대 {chk['차이(%)'].abs().max():.1f}%입니다. 개별 주의 오차는 이보다 클 수 있습니다.")

# ------------------------------------------------------------------ ② 가격
with tab2:
    md("#### 관람료는 얼마나 올랐나")
    left, right = st.columns(2)
    with left:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=yr.index.astype(str), y=yr.평균관람료, mode="lines+markers+text", name="그때 가격",
                                 text=[f"{v:,.0f}" for v in yr.평균관람료], textposition="top center", line=dict(color=PINK, width=2.6)))
        fig.add_trace(go.Scatter(x=yr.index.astype(str), y=yr.실질관람료, mode="lines+markers+text", name="물가를 반영한 가격(2020년 기준)",
                                 text=[f"{v:,.0f}" for v in yr.실질관람료], textposition="bottom center", line=dict(color=RED, width=2.6)))
        base_layout(fig, 420, "연도별 평균 관람료(원)")
        fig.update_yaxes(range=[6500, 11000])
        st.plotly_chart(fig, use_container_width=True)
    with right:
        fig = go.Figure()
        ends = list(hikes.date) + [wk.index.max() + pd.Timedelta(days=7)]
        for i, r in hikes.iterrows():
            fig.add_trace(go.Scatter(x=[r.date, ends[i + 1]], y=[r.주말, r.주말], mode="lines", line=dict(color=RED, width=3),
                                     name="주말 정가", showlegend=i == 0))
            fig.add_trace(go.Scatter(x=[r.date, ends[i + 1]], y=[r.주중, r.주중], mode="lines", line=dict(color=PINK, width=3),
                                     name="주중 정가", showlegend=i == 0))
        s13 = wk.price.rolling(13, min_periods=4).mean()
        fig.add_trace(go.Scatter(x=s13.index, y=s13.values, mode="lines", line=dict(color=DARK, width=2.4), name="실제 평균 결제가(13주 평균)"))
        base_layout(fig, 420, "정가 vs 실제로 낸 금액(원)")
        st.plotly_chart(fig, use_container_width=True)
    pre_p = PRE.평균관람료
    md(
        f"**정가는 {(fee_now/fee_pre-1)*100:.0f}% 올랐지만, 실제로 낸 평균 금액은 물가 상승분 정도만 올랐습니다.**\n\n"
        f"- 주말 일반 관람 정가는 코로나 이전 {fee_pre:,}원에서 {fee_now:,}원으로 올랐습니다(오른쪽 그래프).\n"
        f"- 할인·조조·쿠폰 등을 반영한 실제 평균 관람료는 코로나 이전(2016~2019년 평균) {pre_p:,.0f}원에서 2025년 {p25.평균관람료:,.0f}원으로 {(p25.평균관람료/pre_p-1)*100:.0f}% 올랐고, "
        f"물가를 고려하면 {(p25.실질관람료/PRE.실질관람료-1)*100:+.1f}%로 거의 그대로입니다(왼쪽 그래프).\n"
        "- 평균 금액이 덜 올랐어도 극장에 갈 때 눈에 보이는 가격은 정가입니다. 영진위 소비자 조사에서는 관람료 부담이 극장 관람을 줄인 가장 큰 이유로 꼽혔습니다(탭 ⑦).")

    md("#### 정가는 물가보다 얼마나 더 올랐나")
    fee_y = pd.Series({y_: int(hikes[hikes.date <= pd.Timestamp(f"{y_}-12-31")].iloc[-1].주말) for y_ in yr.index}).loc[2019:2025]
    cpi_y = yr["CPI(2020=100)"].loc[2019:2025]
    fee_i, cpi_i = fee_y / fee_y.loc[2019] * 100, cpi_y / cpi_y.loc[2019] * 100
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=fee_i.index, y=fee_i, mode="lines+markers+text", name="주말 일반 관람 정가", line=dict(color=RED, width=3),
                             text=[""] * (len(fee_i) - 1) + [f"{fee_i.iloc[-1]:.0f}"], textposition="top center"))
    fig.add_trace(go.Scatter(x=cpi_i.index, y=cpi_i, mode="lines+markers+text", name="소비자물가", line=dict(color=GRAY, width=3),
                             text=[""] * (len(cpi_i) - 1) + [f"{cpi_i.iloc[-1]:.0f}"], textposition="bottom center"))
    base_layout(fig, 380, "2019년 = 100 (코로나 직전 해)")
    fig.update_xaxes(tickmode="linear", dtick=1)
    fig.update_yaxes(range=[90, 145])
    st.plotly_chart(fig, use_container_width=True)
    md(f"2019년 이후 주말 정가는 **{fee_i.iloc[-1] - 100:+.0f}%**, 소비자물가는 **{cpi_i.iloc[-1] - 100:+.0f}%** 변했습니다. "
       f"정가가 물가보다 {fee_i.iloc[-1] - cpi_i.iloc[-1]:.0f}%p 더 올랐습니다.")

    md("#### 영화관 한 번, 넷플릭스 한 달과 비교하면 (직접 계산해 보기)")
    q1, q2, q3, q4 = st.columns(4)
    with q1:
        nvis = st.slider("1년에 영화관에 가는 횟수", min_value=1, max_value=24, value=6, key="calc_n")
    with q2:
        npeo = st.radio("함께 가는 인원", [1, 2, 3, 4], index=1, horizontal=True, format_func=lambda v: f"{v}명", key="calc_p")
    with q3:
        dayk = st.radio("요일", ["주말", "주중"], horizontal=True, key="calc_day")
    with q4:
        plan = st.radio("비교할 넷플릭스 요금제", list(NETFLIX), index=1, key="calc_ott")
    f_old, f_new = int(hikes.iloc[1][dayk]), int(hikes.iloc[-1][dayk])      # 코로나 이전 마지막 정가(2018.4~) vs 현재 정가(2022.4~)
    per_visit = f_new * npeo
    m_cost = NETFLIX[plan]
    year_cinema_old, year_cinema_new = f_old * npeo * nvis, f_new * npeo * nvis
    year_ott = m_cost * 12
    mc = st.columns(4)
    mc[0].metric("영화관 1번 (현재 정가)", f"{per_visit:,}원")
    mc[1].metric(f"넷플릭스 {plan} 1달", f"{m_cost:,}원")
    mc[2].metric("영화관 1번 = 넷플릭스", f"{per_visit / m_cost:.1f}달치")
    mc[3].metric("같은 예산으로 갈 수 있는 횟수", f"{nvis * f_old / f_new:.1f}회", f"{nvis * f_old / f_new - nvis:+.1f}회")
    names = ["코로나 이전 정가로 1년", "현재 정가로 1년", f"넷플릭스 {plan} 1년"]
    vals = [year_cinema_old, year_cinema_new, year_ott]
    fig = go.Figure(go.Bar(x=names, y=vals, marker_color=[GRAY, RED, DARK], text=[f"{v:,.0f}원" for v in vals], textposition="outside"))
    base_layout(fig, 360, f"연 {nvis}회, {npeo}명, {dayk} 기준 영화관 1년 비용과 넷플릭스 1년 구독료")
    fig.update_yaxes(range=[0, max(vals) * 1.2])
    st.plotly_chart(fig, use_container_width=True)
    md(f"- 한 번에 {npeo}명이 가면 {per_visit:,}원으로, 넷플릭스 {plan}({m_cost:,}원) **{per_visit / m_cost:.1f}달치**입니다. "
       f"2025년 최저시급({MIN_WAGE[2025]:,}원)으로는 {per_visit / MIN_WAGE[2025]:.1f}시간 일해야 하는 돈입니다.\n"
       f"- 연 {nvis}회 가면 영화관에 **{year_cinema_new:,}원**, 넷플릭스는 1년에 **{year_ott:,}원**입니다. "
       f"영화관에 {nvis}번 가는 돈으로 넷플릭스를 {year_cinema_new / m_cost:.0f}달 볼 수 있습니다.\n"
       f"- 코로나 이전과 같은 돈을 쓰면 연 {nvis}회 보던 사람이 **{nvis * f_old / f_new:.1f}회**만 볼 수 있습니다. "
       "소비자 조사에서 관람 빈도가 줄어든 가장 큰 이유가 관람비 부담이었던 것과 이어집니다(탭 ⑦).")
    md('<div class="note">영화 정가: CGV 일반 2D 관람료 인상표(조사 자료, 코로나 이전 마지막 정가 = 2018.4 인상 후, 현재 = 2022.4 인상 후). 할인·조조·쿠폰은 반영하지 않았습니다. '
       '넷플릭스 요금: 월정액연구소 「넷플릭스 요금제, 최근 오른 거 맞나? 국내 가격 인상 히스토리」(2026.8.11) 기준 광고형 7,000원·스탠다드 13,500원·프리미엄 17,000원. '
       '최저임금: 최저임금위원회.</div>')
    md('<div class="note">정가: CGV 일반 2D 관람료 인상표(조사 자료, 코로나 이전 마지막 정가 = 2018.4 인상 후, 현재 = 2022.4 인상 후). '
                '할인·조조·쿠폰은 반영하지 않았습니다. 적정가 9,000원은 영진위 조사에서 가장 많이 꼽힌 구간 \'8천~1만 원 미만\'의 중간값을 가정한 것입니다. '
                '최저임금: 최저임금위원회.</div>', unsafe_allow_html=True)
    md('<div class="note">정가: CGV 일반 2D 관람료 인상표(조사 자료). 실제 결제가: KOBIS TOP10 매출 ÷ 관객. '
                '연도별: 영진위 결산 매출 ÷ 관객, 통계청 소비자물가지수(2020년=100)로 물가 반영.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ③ 감염병
with tab3:
    DATA_START, DATA_END = pd.Timestamp("2020-01-26"), pd.Timestamp("2023-09-03")
    cases = wk.cases.where((wk.index >= DATA_START) & (wk.index <= DATA_END))   # 자료가 없는 주는 비워 둠
    vmax = float(np.nanmax(wk.vs_base.values))
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=wk.index, y=cases.clip(lower=1), fill="tozeroy", name="주간 확진자(왼쪽)",
                             line=dict(color=PINK, width=1.2), fillcolor="rgba(255,141,153,.25)", connectgaps=False),
                  secondary_y=False)
    fig.add_trace(go.Scatter(x=wk.index, y=wk.vs_base, name="매출(오른쪽, 코로나 이전 같은 주 = 100)", line=dict(color=RED, width=2.4)),
                  secondary_y=True)
    fig.update_yaxes(type="log", secondary_y=False, range=[2.5, 6.9], title_text="주간 확진자(명)",
                     tickvals=[1000, 10000, 100000, 1000000], ticktext=["1,000", "10,000", "100,000", "1,000,000"])
    fig.update_yaxes(secondary_y=True, range=[0, max(150, int(vmax * 1.12))], title_text="매출 (코로나 이전 같은 주 = 100)", showgrid=False)
    x0, x1 = wk.index.min(), wk.index.max()
    for a_, b_, lab in [(x0, DATA_START, "확진자 자료 없음(코로나 이전)"), (DATA_END, x1, "확진자 자료 없음(2023.9 이후)")]:
        fig.add_shape(type="rect", x0=a_, x1=b_, y0=0, y1=1, yref="paper", fillcolor="rgba(0,0,0,.04)", line=dict(width=0), layer="below")
        fig.add_annotation(x=a_ + (b_ - a_) / 2, y=0.04, yref="paper", text=lab, showarrow=False, font=dict(size=11, color="#888"))
    vline(fig, CUT, "2022.4.18 거리두기 전면 해제")
    base_layout(fig, 560)
    st.plotly_chart(fig, use_container_width=True)

    WAVES = [("1차 확산 (2020.2~4)", "2020-02-16", "2020-04-12"), ("3차 확산 (2020.11~2021.1)", "2020-11-22", "2021-01-24"),
             ("4차 확산 (2021.7~9)", "2021-07-11", "2021-09-26"), ("오미크론 (2022.2~4)", "2022-02-20", "2022-04-17"),
             ("재확산 (2022.7~8)", "2022-07-17", "2022-08-28")]
    rows, raw = [], []
    for name, a_, b_ in WAVES:
        w_ = wk.loc[a_:b_]
        raw.append((w_.cases.mean(), w_.vs_base.median()))
        rows.append({"시기": name, "주평균 확진자(명)": f"{w_.cases.mean():,.0f}", "매출(코로나 이전 같은 주 = 100)": f"{w_.vs_base.median():,.0f}"})
    md("**확진자가 많았던 시기별 매출**")
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    lo_s, hi_s = min(r[1] for r in raw[:4]), max(r[1] for r in raw[:4])
    last_c, last_s = raw[-1]
    md(
        f"**코로나19 확산과 거리두기는 매출이 급락한 초기 상황을 설명하는 주요 요인으로 볼 수 있습니다.** 확진자가 늘던 시기에는 매출이 코로나 이전의 {lo_s:.0f}~{hi_s:.0f}% 수준까지 떨어졌습니다.\n\n"
        f"**그러나 감염병만으로 장기 침체를 설명하기는 어렵습니다.** 확진자가 가장 많았던 2022년 7~8월(주평균 약 {last_c/1e4:,.0f}만 명)에도 "
        f"매출은 코로나 이전의 {last_s:.0f}% 수준까지 돌아왔고, 거리두기가 풀린 뒤 확진자 자료가 있는 2023년 9월까지도 코로나 이전 수준을 회복하지 못했습니다. "
        "감염에 대한 걱정이 남아 영향을 줬을 가능성은 있지만, 이 자료만으로는 확인할 수 없습니다.")
    md('<div class="note">확진자: 질병관리청 확진환자 발생현황(2020.1~2023.9, 주 단위 합계). 회색 구간은 자료가 없는 기간입니다. '
                '코로나 이전 같은 주 = 2016~2019년 같은 주차 평균.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ④ 스크린 몰아주기
with tab4:
    md("#### 극장(스크린)은 그대로인데, 스크린 하나당 관객은 절반으로")
    left, right = st.columns(2)
    with left:
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Bar(x=yr.index.astype(str), y=yr.스크린당관객만, name="스크린 1개당 연 관객(만 명)",
                             marker_color=[RED if i in (2019, 2025) else PINK for i in yr.index],
                             text=[f"{v:.1f}" for v in yr.스크린당관객만], textposition="outside"), secondary_y=False)
        fig.add_trace(go.Scatter(x=yr.index.astype(str), y=yr.스크린수, name="전국 스크린 수(개)", mode="lines+markers",
                                 line=dict(color=DARK, width=2)), secondary_y=True)
        fig.update_yaxes(range=[0, 11], secondary_y=False)
        fig.update_yaxes(range=[0, 4000], secondary_y=True, showgrid=False)
        base_layout(fig, 400, "스크린 수와 스크린당 관객")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        mv5 = movies[(movies["rank"] <= 5) & (movies.year <= 2025)]
        nweeks = mv5.groupby("year").date.nunique()
        g5 = mv5.groupby("year").agg(매출점유=("salesShare", "sum"), 스크린점유=("scr_share", "sum")).div(nweeks, axis=0)
        fig = go.Figure()
        fig.add_trace(go.Bar(x=g5.index.astype(str), y=g5.매출점유, name="상위 5개 영화의 매출 점유(%)", marker_color=PINK))
        fig.add_trace(go.Bar(x=g5.index.astype(str), y=g5.스크린점유, name="상위 5개 영화의 스크린 점유 합계(%)", marker_color=RED))
        fig.update_layout(barmode="group")
        base_layout(fig, 400, "주간 상위 5개 영화가 차지하는 비중(연 평균)")
        st.plotly_chart(fig, use_container_width=True)
    r19, r25 = yr.loc[2019], yr.loc[2025]
    md(
        f"- 전국 스크린 수는 2019년 {r19.스크린수:,.0f}개, 2025년 {r25.스크린수:,.0f}개로 거의 같습니다. "
        f"그런데 스크린 하나당 관객은 {r19.스크린당관객만:.1f}만 명에서 {r25.스크린당관객만:.1f}만 명으로 절반 아래로 줄었습니다. "
        "이것은 극장 시설은 그대로인데 관객이 줄었다는 뜻이고, 스크린 몰아주기가 심해졌다는 뜻은 아닙니다.\n"
        f"- 주간 상위 5개 영화의 매출 점유는 2019년 {g5.loc[2019,'매출점유']:.0f}%, 2025년 {g5.loc[2025,'매출점유']:.0f}%이고, "
        f"스크린 점유 합계는 {g5.loc[2019,'스크린점유']:.0f}%에서 {g5.loc[2025,'스크린점유']:.0f}%입니다. "
        "상위 영화에 스크린이 몰리는 구조는 코로나 이전에도 있었고, 코로나 이후 더 심해졌다는 증거는 이 자료에서 보이지 않습니다.")

    md('<div class="note">스크린 점유 = 영화가 상영된 스크린 수 ÷ 그 해 전국 스크린 수(한 스크린에서 여러 영화를 상영하므로 영화 5편의 합이 100%를 넘을 수 있음). '
                '매출 점유 = 그 주 전체 매출에서 해당 영화들이 차지한 비율. 2026년은 제외했습니다.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ⑤ 한국 영화 vs 외국 영화
with tab5:
    left, right = st.columns(2)
    with left:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=yr.index.astype(str), y=yr.한국관객만, name="한국 영화", marker_color=RED))
        fig.add_trace(go.Bar(x=yr.index.astype(str), y=yr.외국관객만, name="외국 영화", marker_color=PINK))
        fig.update_layout(barmode="group")
        base_layout(fig, 400, "한국 영화 vs 외국 영화 관객(만 명)")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=yr.index, y=yr.한국관객만 / PRE.한국관객만 * 100, mode="lines+markers", name="한국 영화", line=dict(color=RED, width=2.6)))
        fig.add_trace(go.Scatter(x=yr.index, y=yr.외국관객만 / PRE.외국관객만 * 100, mode="lines+markers", name="외국 영화", line=dict(color=GRAY, width=2.6)))
        fig.add_shape(type="line", xref="paper", x0=0, x1=1, y0=100, y1=100, line=dict(color=DARK, dash="dot", width=1))
        base_layout(fig, 400, "코로나 이전 평균 = 100")
        fig.update_xaxes(tickmode="linear", dtick=1)
        fig.update_yaxes(range=[0, 125])
        st.plotly_chart(fig, use_container_width=True)
    kr, fr = p25.한국관객만, p25.외국관객만
    kr24, fr24 = yr.loc[2024, "한국관객만"], yr.loc[2024, "외국관객만"]
    share_pre = (PRE.한국관객만 / PRE.관객만) * 100
    md(
        f"- 2025년 관객은 코로나 이전 평균의 한국 영화 **{kr/PRE.한국관객만*100:.0f}%**, 외국 영화 **{fr/PRE.외국관객만*100:.0f}%**입니다. 한국 영화의 감소가 훨씬 큽니다.\n"
        f"- 한국 영화의 관객 점유는 코로나 이전 평균 {share_pre:.0f}%에서 2025년 {kr/p25.관객만*100:.0f}%로 낮아졌습니다.\n"
        f"- 2025년에는 전년 대비 한국 영화가 {(kr/kr24-1)*100:+.0f}%({kr24:,.0f}만 → {kr:,.0f}만 명), 외국 영화가 {(fr/fr24-1)*100:+.0f}%({fr24:,.0f}만 → {fr:,.0f}만 명)로 정반대로 움직였습니다. "
        "극장 관람 자체가 줄어든 것만으로는 이 차이를 설명하기 어렵고, 한국 영화 쪽의 흥행 부진이 큰 몫을 한다고 볼 수 있습니다.\n"
        "- 한국 영화 관객은 해마다 변동이 큽니다(2021년 1,822만 → 2024년 7,147만 → 2025년 4,358만 명). 몇몇 대작의 성패에 시장이 크게 좌우되는 구조로 보입니다.")
    md('<div class="note">자료: 영화진흥위원회 한국 영화산업 결산(관객 수). 한국·외국 영화별 개봉 편수나 100만 관객 영화 수는 확보한 자료에 없어 나누어 보지 못했습니다.</div>',
                unsafe_allow_html=True)

# ------------------------------------------------------------------ ⑥ 공급과 OTT
with tab6:
    idx = yr[["관객만", "개봉편수", "100만이상편수"]] / PRE[["관객만", "개봉편수", "100만이상편수"]] * 100
    md("#### 영화를 적게 만들어서 관객이 줄었을까?")
    left, right = st.columns(2)
    for colx, key, name in [(left, "개봉편수", "개봉 편수"), (right, "100만이상편수", "100만 명 이상 본 영화 수")]:
        with colx:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=idx.index.astype(str), y=idx.관객만, mode="lines+markers", name="관객 수", line=dict(color=RED, width=2.6)))
            fig.add_trace(go.Scatter(x=idx.index.astype(str), y=idx[key], mode="lines+markers", name=name, line=dict(color=GRAY, width=2.6)))
            fig.add_shape(type="line", x0=0, x1=1, xref="paper", y0=100, y1=100, line=dict(color=DARK, dash="dot", width=1))
            base_layout(fig, 380, f"관객 수와 {name} (코로나 이전 평균 = 100)")
            fig.update_yaxes(range=[0, 130])
            st.plotly_chart(fig, use_container_width=True)
    md(
        f"- 2025년 개봉 편수는 코로나 이전 평균과 거의 같은데({PRE.개봉편수:,.0f}편 → {yr.loc[2025,'개봉편수']:,.0f}편), "
        f"관객은 {abs(yr.loc[2025,'관객만']/PRE.관객만-1)*100:.0f}% 줄었습니다.\n"
        f"- 다만 100만 명 이상 본 영화는 {PRE['100만이상편수']:.0f}편에서 {yr.loc[2025,'100만이상편수']:.0f}편으로 줄었습니다. "
        "영화를 적게 만들어서가 아니라, 많이 보는 영화가 줄었다는 뜻입니다.")

    md("#### 정체기에 매출을 좌우한 것은 대작 한 편")
    t1 = movies[movies["rank"] == 1].set_index("date").sales_eok
    pw = wk.loc[START_STALL:, ["sales_eok"]].copy()
    pw["top1"] = t1.reindex(pw.index)
    pw["rest"] = pw.sales_eok - pw.top1
    pw["grp"], bins = pd.qcut(pw.top1, 3, labels=["작은 주", "중간인 주", "큰 주"], retbins=True)
    q1_, q2_ = bins[1], bins[2]
    gg = pw.groupby("grp", observed=True)[["top1", "rest"]].mean()
    gg.index = [f"1위 영화 매출이 작은 주<br>({q1_:.0f}억 원 미만)", f"1위 영화 매출이 중간인 주<br>({q1_:.0f}억 이상 {q2_:.0f}억 미만)",
                f"1위 영화 매출이 큰 주<br>({q2_:.0f}억 원 이상)"]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=list(gg.index), y=gg.top1, name="1위 영화 매출", marker_color=RED, text=[f"{v:,.0f}" for v in gg.top1], textposition="inside"))
    fig.add_trace(go.Bar(x=list(gg.index), y=gg.rest, name="2위 이하 영화 매출", marker_color=PINK, text=[f"{v:,.0f}" for v in gg.rest], textposition="inside"))
    fig.update_layout(barmode="stack")
    fig.add_shape(type="line", xref="paper", x0=0, x1=1, y0=seg["코로나 이전"], y1=seg["코로나 이전"], line=dict(color=DARK, width=1.4, dash="dash"))
    fig.add_annotation(xref="paper", x=0, y=seg["코로나 이전"], text=f"코로나 이전 주평균 {seg['코로나 이전']:,.0f}억", showarrow=False, xanchor="left", yshift=12, font=dict(size=11, color=DARK))
    base_layout(fig, 400, f"{START_STALL.year}년 {START_STALL.month}월 이후 주평균 매출(억 원)을 1위 영화 매출 크기로 나눠 본 것")
    st.plotly_chart(fig, use_container_width=True)
    lo_t, hi_t = gg.sum(axis=1).iloc[0], gg.sum(axis=1).iloc[-1]
    md(
        f"정체기(2022년 8월 이후)의 주를 1위 영화의 주간 매출이 작은 순서로 3등분하면(작은 주 = {q1_:.0f}억 원 미만, 큰 주 = {q2_:.0f}억 원 이상, 나머지는 중간), 1위 영화 매출이 큰 주의 시장 매출은 주평균 **{hi_t:,.0f}억 원**으로 "
        f"코로나 이전 수준({seg['코로나 이전']:,.0f}억 원)에 가까웠고, 작은 주는 **{lo_t:,.0f}억 원**에 그쳤습니다. 1위 영화의 매출이 시장 매출의 일부이므로 일부는 당연하지만, "
        f"2위 이하 영화 매출도 대작이 있는 주에 더 컸습니다({gg.rest.iloc[0]:,.0f}억 → {gg.rest.iloc[-1]:,.0f}억 원). "
        "볼 만한 대작이 있으면 극장을 찾고, 없으면 찾지 않는 것으로 보입니다. 극장 관람이 '꼭 가야 하는 일'에서 '볼 만한 영화가 있을 때 고르는 선택적 지출'로 바뀐 모습과 맞습니다.")

    md("#### OTT 이용률은 어떻게 변했나")
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=yr.index, y=yr.OTT이용률, name="OTT 이용률(%, 왼쪽)", mode="lines+markers",
                             line=dict(color=GRAY, width=2.6)), secondary_y=False)
    fig.add_trace(go.Scatter(x=yr.index, y=idx.관객만, name="관객 수(코로나 이전 평균 = 100, 오른쪽)", mode="lines+markers",
                             line=dict(color=RED, width=2.6)), secondary_y=True)
    fig.update_yaxes(range=[0, 100], secondary_y=False)
    fig.update_yaxes(range=[0, 125], secondary_y=True, showgrid=False)
    fig.update_xaxes(tickmode="linear", dtick=1)
    fig.add_shape(type="line", x0=2019.5, x1=2019.5, y0=0, y1=1, yref="paper", line=dict(color=GRAY, width=1, dash="dot"))
    fig.add_annotation(x=2019.5, y=0.02, yref="paper", text="2019년 조사 기준 개편(앞뒤 비교 주의)", showarrow=False, xanchor="left", font=dict(size=11, color="#666"))
    base_layout(fig, 380, "OTT 이용률과 관객 수")
    st.plotly_chart(fig, use_container_width=True)
    md(
        f"OTT 이용률은 2016년 {yr.OTT이용률.iloc[0]:.0f}%에서 2025년 {yr.OTT이용률.iloc[-1]:.0f}%로 꾸준히 올랐습니다. 관객이 줄던 시기와 겹치지만, "
        "이 통계만으로 OTT 때문에 관객이 줄었다고 말할 수는 없습니다(비교 연도가 10개뿐이고 2019년에 조사 방식이 바뀌었습니다). "
        "다만 영진위 소비자 조사에서 극장 관람이 줄었다는 사람들은 그 이유로 'OTT에 볼만한 영화·시리즈가 많아서'(17.5%), "
        "'극장 개봉 후 OTT·VOD로 볼 수 있어서'(17.4%)를 꼽았습니다(탭 ⑦).")
    md('<div class="note">자료: 영화진흥위원회 전국극장조사·영화산업 결산, KOBIS, 방송통계포털 OTT 이용률. '
                '2026년은 연간 조사 전이라 제외했습니다.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ⑦ 소비자 조사
with tab7:
    md("#### 극장 관람이 줄었다는 소비자가 절반 가까이")
    freq = [("매우 감소", 16.5, RED, "white"), ("약간 감소", 29.3, PINK, DARK), ("비슷", 42.1, "#E3E5E8", DARK),
            ("약간 증가", 11.0, "#B8BCC4", DARK), ("매우 증가", 1.1, "#8A8F98", "white")]
    fig = go.Figure()
    for name, v, c, tc in freq:
        fig.add_trace(go.Bar(y=["직전 1년 대비 극장 관람 빈도"], x=[v], name=name, orientation="h", marker_color=c,
                             text=[f"{v}%" if v >= 5 else ""], textposition="inside", textfont=dict(color=tc)))
    fig.update_layout(barmode="stack")
    base_layout(fig, 230)
    fig.update_xaxes(range=[0, 100], ticksuffix="%")
    st.plotly_chart(fig, use_container_width=True)

    pm = st.columns([1, 1, 2])
    pm[0].metric("관람 빈도가 줄었다", "45.8%")
    pm[1].metric("관람 빈도가 늘었다", "12.1%")
    st.write("")
    md("#### 줄었다고 답한 사람들은 왜 줄였나")
    reasons = [("극장 관람비가 부담스러워서", 25.1), ("볼만한 영화가 없어서", 21.5),
               ("OTT에 볼만한 영화·시리즈가 많아서", 17.5), ("극장 개봉 후 OTT·VOD 등으로 볼 수 있어서", 17.4)]
    fig = go.Figure(go.Bar(y=[r[0] for r in reasons][::-1], x=[r[1] for r in reasons][::-1], orientation="h",
                           marker_color=[PINK, PINK, PINK, RED], text=[f"{r[1]}%" for r in reasons][::-1], textposition="outside"))
    base_layout(fig, 300, "극장 관람이 줄어든 이유(감소했다는 응답자 중 %)")
    fig.update_xaxes(range=[0, 32], ticksuffix="%")
    st.plotly_chart(fig, use_container_width=True)

    md("#### 소비자가 적정하다고 본 티켓값 vs 현재 티켓값")
    fig = go.Figure()
    fig.add_trace(go.Bar(y=["소비자가 가장 많이 꼽은 적정 티켓값<br>(41.0%)"], x=[2000], base=[8000], orientation="h", marker_color=PINK,
                         text=["8,000원 이상 10,000원 미만"], textposition="inside", insidetextanchor="middle", name="적정 티켓값"))
    fig.add_trace(go.Bar(y=["현재 일반관 티켓값"], x=[1000], base=[14000], orientation="h", marker_color=RED,
                         text=["14,000~15,000원"], textposition="outside", name="현재 티켓값"))
    base_layout(fig, 260)
    fig.update_layout(showlegend=False, bargap=0.45)
    fig.update_xaxes(range=[6000, 17000], title_text="원", tickvals=[6000, 8000, 10000, 12000, 14000, 16000], tickformat=",")
    st.plotly_chart(fig, use_container_width=True)
    md("가장 많이 꼽힌 적정 가격(8천~1만 원 미만)과 현재 티켓값(1만 4천~1만 5천 원) 사이에는 **최소 4,000원, 최대 7,000원**의 차이가 있습니다.")
    md(
        "- 최근 1년 극장 관람이 직전 1년보다 줄었다는 응답이 **45.8%**로, 늘었다는 응답(12.1%)의 약 4배입니다.\n"
        "- 줄었다는 사람들이 꼽은 이유는 **관람비 부담(25.1%)**이 가장 많았고, **볼만한 영화가 없다(21.5%)**, **OTT 관련 이유(17.5%, 17.4%)**가 뒤를 이었습니다.\n"
        "- 소비자가 적정하다고 생각하는 가격은 8천~1만 원 미만(41.0%)으로, 현재 정가(1만 4천~1만 5천 원)와 차이가 큽니다. "
        "보고서는 코로나19 이후 가격 인상과 물가 상승이 겹치면서 극장 관람을 '선택적 지출'로 여기는 경향이 강해졌다고 설명합니다.\n"
        f"- 앞의 통계와 이어 보면 같은 방향입니다. 가격은 주말 정가 {fee_pre:,}원에서 {fee_now:,}원으로 올랐고(탭 ②), "
        "볼 영화는 한국 영화 관객과 100만 명 이상 본 영화 수가 크게 줄었으며(탭 ⑤, ⑥), OTT 이용률은 꾸준히 올랐습니다(탭 ⑥).")
    md('<div class="note">자료: 영화진흥위원회 「영화콘텐츠 소비트렌드 연구」 소비자 조사(2025년 10월 실시, 전국 만 14~69세 중 2024.10~2025.9에 극장·OTT 등으로 영화를 1편 이상 본 사람). '
                '영화를 한 편도 보지 않은 사람은 제외되고, 비교 대상은 코로나 이전이 아니라 직전 1년입니다. 소비자가 스스로 꼽은 이유라서 실제 영향의 크기를 뜻하지는 않습니다.</div>',
                unsafe_allow_html=True)

st.divider()
st.caption("산업데이터시각화 개인 프로젝트 · 데이터: KOBIS, 영화진흥위원회, 질병관리청, 통계청, 방송통계포털 · "
           "AI 활용: Claude로 분석 코드·차트·대시보드 초안을 작성하고 결과 확인과 해석은 직접 검토")
