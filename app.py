"""극장은 그대로, 관객은 반토막 - 코로나 이후 한국 영화시장 침체 분석 대시보드
데이터: KOBIS 주간 박스오피스 TOP10(2016~), 영화진흥위원회 전국극장조사·영화산업 결산,
        질병관리청 확진환자 발생현황, 통계청 CPI, 방송통계포털 OTT 이용률
'코로나 이전' 기준 = 2016~2019년(연도별) 또는 2016.1~2020.2(주간 구간 평균)
"""
from pathlib import Path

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
.kpi { background: #FFF3F4; border-radius: 14px; padding: 14px 18px; }
.kpi b { display:block; font-size: 1.7rem; color: #FF2B3A; line-height: 1.2; }
.kpi span { font-size: .85rem; color: #555; }
.note { font-size: .82rem; color: #777; margin-top: -.3rem; }
.stTabs [data-baseweb="tab"] { font-weight: 700; font-size: 1.02rem; }
.stTabs [aria-selected="true"] { color: #FF2B3A !important; }
</style>
""", unsafe_allow_html=True)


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
EVENTS = [("2020-02-09", "코로나19 확산"), ("2021-07-12", "수도권 4단계"), ("2022-04-18", "거리두기 전면 해제")]


def base_layout(fig, height=430, title=None):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50 if title else 20, b=10),
                      paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(family="Pretendard, sans-serif", size=13, color=DARK),
                      legend=dict(orientation="h", y=1.1, x=0), title=dict(text=title, x=0, font=dict(size=16)))
    fig.update_xaxes(showgrid=False, linecolor="#DDD")
    fig.update_yaxes(gridcolor="#EEE", zeroline=False, tickformat=",")
    return fig


def vline(fig, x, label):
    fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=1, yref="paper", line=dict(color=GRAY, width=1, dash="dot"))
    fig.add_annotation(x=x, y=1, yref="paper", text=label, showarrow=False, textangle=-90,
                       xanchor="right", yanchor="top", font=dict(size=11, color="#666"))


def kpi(col, label, value):
    col.markdown(f'<div class="kpi"><span>{label}</span><b>{value}</b></div>', unsafe_allow_html=True)


seg = {n: wk.loc[a:b, "sales_eok"].mean() for a, b, n in SEGMENTS}
START_COVID, START_STALL = SEGMENTS[1][0], SEGMENTS[4][0]
ratio_now = seg["정체"] / seg["코로나 이전"] * 100

st.title("🎬 극장은 그대로, 관객은 반토막")
st.markdown('<div class="sub">코로나가 끝난 지 4년, 한국 영화관객은 왜 코로나 이전의 절반일까? '
            '언제 무너졌는지 찾고, 가격·감염병·스크린 몰아주기·공급·OTT를 하나씩 확인합니다.</div>', unsafe_allow_html=True)

p25 = yr.loc[2025]
fee_pre, fee_now = int(hikes.iloc[1].주말), int(hikes.iloc[-1].주말)      # 코로나 이전(2018.4~) 주말 정가 → 현재 주말 정가
k = st.columns(4)
kpi(k[0], "연 관객 수: 2025년 ÷ 코로나 이전 평균", f"{p25.관객만 / PRE.관객만 * 100:,.0f}%")
kpi(k[1], f"전국 스크린 수: 2025년 (코로나 이전 평균 {PRE.스크린수:,.0f}개)", f"{p25.스크린수:,.0f}개")
kpi(k[2], f"주말 일반 관람 정가: {fee_pre:,}원 → {fee_now:,}원", f"{(fee_now / fee_pre - 1) * 100:+.0f}%")
kpi(k[3], f"주간 매출: {START_STALL:%Y.%m} 이후 ÷ 코로나 이전", f"{ratio_now:,.0f}%")
st.markdown('<div class="note">코로나 이전 기준: 연도별 지표 = 2016~2019년 평균, 주간 매출 = 2016년 1월~2020년 2월 평균. '
            '연간 지표는 2025년까지, 주간 지표는 2026년 11월 말까지의 자료입니다.</div>', unsafe_allow_html=True)
st.write("")

tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(["① 관객은 언제 무너졌나", "② 가격으로 메울 수 있나", "③ 감염병으로 설명되나",
                                              "④ 스크린은 그대로인가", "⑤ 한국 영화 vs 외국 영화", "⑥ 공급과 OTT", "⑦ 소비자는 뭐라고 하나"])

# ------------------------------------------------------------------ ① 이변
with tab1:
    st.markdown("#### 연간 관객 수")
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
    st.markdown(
        f"- 2025년 관객은 {p25.관객만:,.0f}만 명으로 코로나 이전 평균({PRE.관객만:,.0f}만 명)의 **{p25.관객만/PRE.관객만*100:.0f}%**입니다.\n"
        f"- 코로나 이후 가장 많이 회복한 해는 {best_after}년({yr.loc[best_after,'관객만']:,.0f}만 명, 코로나 이전의 {yr.loc[best_after,'관객만']/PRE.관객만*100:.0f}%)이었고, "
        f"그 뒤 다시 줄어 2025년에는 한 번 더 내려갔습니다. 일시적 회복 지연이 아니라 회복이 이어지지 못한 것입니다.")

    st.markdown("#### 주간 시장 매출: 언제 꺾였나")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=wk.index, y=wk.sales_eok, mode="lines", name="주간 시장 매출(억 원, 추정)", line=dict(color=RED, width=2)))
    for a_, b_, name in SEGMENTS:
        sg = wk.loc[a_:b_, "sales_eok"]
        fig.add_shape(type="line", x0=a_, x1=b_, y0=sg.mean(), y1=sg.mean(), line=dict(color=DARK, width=1.6, dash="dash"))
        fig.add_annotation(x=a_ + (b_ - a_) / 2, y=sg.mean(), text=f"{name} {sg.mean():,.0f}억", showarrow=False, yshift=14, font=dict(size=11, color=DARK))
    for d_, lab in EVENTS:
        vline(fig, d_, lab)
    base_layout(fig, 450, "주간 시장 매출(억 원, 추정)")
    st.plotly_chart(fig, use_container_width=True)
    st.markdown(
        f"**주간 매출은 두 번 크게 꺾였습니다.**\n\n"
        f"- **{START_COVID.year}년 {START_COVID.month}월 (코로나 시작):** 주평균 매출이 {seg['코로나 이전']:,.0f}억 원에서 {seg['직격']:,.0f}억 원으로 급락했습니다.\n"
        f"- **{START_STALL.year}년 {START_STALL.month}월 이후 (회복이 멈춤):** {seg['반짝 회복']:,.0f}억 원까지 올랐다가 다시 내려와, "
        f"그 뒤로는 주평균 {seg['정체']:,.0f}억 원(코로나 이전의 {ratio_now:,.0f}%)에 머물러 있습니다.")
    st.markdown('<div class="note">시장 매출은 KOBIS 주간 TOP10 매출 ÷ TOP10 매출 점유율로 추정한 값입니다. '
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
    st.markdown("#### 관람료는 얼마나 올랐나")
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
    st.markdown(
        f"**정가는 {(fee_now/fee_pre-1)*100:.0f}% 올랐지만, 실제로 낸 평균 금액은 물가 상승분 정도만 올랐습니다.**\n\n"
        f"- 주말 일반 관람 정가는 코로나 이전 {fee_pre:,}원에서 {fee_now:,}원으로 올랐습니다(오른쪽 그래프).\n"
        f"- 할인·조조·쿠폰 등을 반영한 실제 평균 관람료는 코로나 이전(2016~2019년 평균) {pre_p:,.0f}원에서 2025년 {p25.평균관람료:,.0f}원으로 {(p25.평균관람료/pre_p-1)*100:.0f}% 올랐고, "
        f"물가를 고려하면 {(p25.실질관람료/PRE.실질관람료-1)*100:+.1f}%로 거의 그대로입니다(왼쪽 그래프).\n"
        "- 평균 금액이 덜 올랐어도 극장에 갈 때 눈에 보이는 가격은 정가입니다. 영진위 소비자 조사에서는 관람료 부담이 극장 관람을 줄인 가장 큰 이유로 꼽혔습니다(탭 ⑦).")

    st.markdown("#### 가격을 올리면 줄어든 매출을 메울 수 있을까? (직접 계산해 보기)")
    st.markdown('<div class="note">2025년을 출발점으로, 관객과 관람료가 얼마나 바뀌면 매출이 코로나 이전(연 평균)만큼 돌아오는지 계산합니다. '
                '실제 예측이 아니라 단순 곱셈(매출 = 관객 × 평균 관람료)입니다.</div>', unsafe_allow_html=True)
    s1, s2 = st.columns(2)
    with s1:
        da = st.slider("관객 변화 (2025년 대비 %)", min_value=-30, max_value=100, value=0, step=5, key="sim_aud")
    with s2:
        dp = st.slider("평균 관람료 변화 (2025년 대비 %)", min_value=-30, max_value=100, value=0, step=5, key="sim_price")
    aud_sim = p25.관객만 * (1 + da / 100)
    price_sim = p25.평균관람료 * (1 + dp / 100)
    sales_sim = aud_sim * price_sim / 1e4            # 억 원
    need = PRE.매출억 / p25.매출억                    # 코로나 이전 매출 ÷ 2025년 매출
    m = st.columns(3)
    m[0].metric("예상 연 매출", f"{sales_sim:,.0f}억 원")
    m[1].metric("코로나 이전 매출 대비", f"{sales_sim / PRE.매출억 * 100:,.0f}%")
    m[2].metric("부족한 매출", f"{max(PRE.매출억 - sales_sim, 0):,.0f}억 원")
    fig = go.Figure(go.Bar(x=["코로나 이전 평균", "2025년 실제", "내가 정한 조건"], y=[PRE.매출억, p25.매출억, sales_sim],
                           marker_color=[GRAY, PINK, RED], text=[f"{v:,.0f}" for v in (PRE.매출억, p25.매출억, sales_sim)], textposition="outside"))
    base_layout(fig, 340, "연 매출(억 원)")
    fig.update_yaxes(range=[0, max(PRE.매출억, sales_sim) * 1.18])
    st.plotly_chart(fig, use_container_width=True)
    need_aud = need / (1 + dp / 100) - 1
    st.markdown(
        f"- 관객이 2025년 그대로라고 가정하면, 코로나 이전 매출을 되찾으려면 평균 관람료를 **{(need-1)*100:.0f}%** 올려야 합니다"
        f"(약 {p25.평균관람료*need:,.0f}원, 지금까지 가장 높았던 정가 {hikes.주말.max():,}원보다 높은 금액입니다).\n"
        f"- 반대로 관람료가 그대로라면 관객이 **{(need-1)*100:.0f}%** 늘어야 합니다.\n"
        f"- 관람료를 2025년보다 {dp:+d}%로 정하면, 관객이 2025년 대비 **{need_aud*100:+.0f}%**가 되어야 코로나 이전 매출이 됩니다.")
    st.markdown('<div class="note">이 계산은 가격을 바꿔도 관객이 변하지 않는다고 가정한 단순 곱셈입니다. 실제로는 가격을 올리면 관객이 더 줄 수도 있어서 '
                '현실의 수요 변화를 예측하지는 못합니다. 가격을 낮추는 경우도 슬라이더로 계산해 볼 수 있습니다(예: 관람료 -20%일 때 필요한 관객 변화).</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="note">정가: CGV 일반 2D 관람료 인상표(조사 자료). 실제 결제가: KOBIS TOP10 매출 ÷ 관객. '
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
    fig.update_layout(margin=dict(l=10, r=10, t=70, b=10), legend=dict(orientation="h", y=1.14, x=0))
    st.plotly_chart(fig, use_container_width=True)

    WAVES = [("1차 확산 (2020.2~4)", "2020-02-16", "2020-04-12"), ("3차 확산 (2020.11~2021.1)", "2020-11-22", "2021-01-24"),
             ("4차 확산 (2021.7~9)", "2021-07-11", "2021-09-26"), ("오미크론 (2022.2~4)", "2022-02-20", "2022-04-17"),
             ("재확산 (2022.7~8)", "2022-07-17", "2022-08-28")]
    rows, raw = [], []
    for name, a_, b_ in WAVES:
        w_ = wk.loc[a_:b_]
        raw.append((w_.cases.mean(), w_.vs_base.median()))
        rows.append({"시기": name, "주평균 확진자(명)": f"{w_.cases.mean():,.0f}", "매출(코로나 이전 같은 주 = 100)": f"{w_.vs_base.median():,.0f}"})
    st.markdown("**확진자가 많았던 시기별 매출**")
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    lo_s, hi_s = min(r[1] for r in raw[:4]), max(r[1] for r in raw[:4])
    last_c, last_s = raw[-1]
    st.markdown(
        f"**코로나19 확산과 거리두기는 매출이 급락한 초기 상황을 설명하는 주요 요인으로 볼 수 있습니다.** 확진자가 늘던 시기에는 매출이 코로나 이전의 {lo_s:.0f}~{hi_s:.0f}% 수준까지 떨어졌습니다.\n\n"
        f"**그러나 감염병만으로 장기 침체를 설명하기는 어렵습니다.** 확진자가 가장 많았던 2022년 7~8월(주평균 약 {last_c/1e4:,.0f}만 명)에도 "
        f"매출은 코로나 이전의 {last_s:.0f}% 수준까지 돌아왔고, 거리두기가 풀린 뒤 확진자 자료가 있는 2023년 9월까지도 코로나 이전 수준을 회복하지 못했습니다. "
        "감염에 대한 걱정이 남아 영향을 줬을 가능성은 있지만, 이 자료만으로는 확인할 수 없습니다.")
    st.markdown('<div class="note">확진자: 질병관리청 확진환자 발생현황(2020.1~2023.9, 주 단위 합계). 회색 구간은 자료가 없는 기간입니다. '
                '코로나 이전 같은 주 = 2016~2019년 같은 주차 평균.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ④ 스크린 몰아주기
with tab4:
    st.markdown("#### 극장(스크린)은 그대로인데, 스크린 하나당 관객은 절반으로")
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
    st.markdown(
        f"- 전국 스크린 수는 2019년 {r19.스크린수:,.0f}개, 2025년 {r25.스크린수:,.0f}개로 거의 같습니다. "
        f"그런데 스크린 하나당 관객은 {r19.스크린당관객만:.1f}만 명에서 {r25.스크린당관객만:.1f}만 명으로 절반 아래로 줄었습니다. "
        "이것은 극장 시설은 그대로인데 관객이 줄었다는 뜻이고, 스크린 몰아주기가 심해졌다는 뜻은 아닙니다.\n"
        f"- 주간 상위 5개 영화의 매출 점유는 2019년 {g5.loc[2019,'매출점유']:.0f}%, 2025년 {g5.loc[2025,'매출점유']:.0f}%이고, "
        f"스크린 점유 합계는 {g5.loc[2019,'스크린점유']:.0f}%에서 {g5.loc[2025,'스크린점유']:.0f}%입니다. "
        "상위 영화에 스크린이 몰리는 구조는 코로나 이전에도 있었고, 코로나 이후 더 심해졌다는 증거는 이 자료에서 보이지 않습니다.")

    st.markdown("#### 영화 한 편으로 보는 스크린 몰아주기 (직접 골라 보기)")
    years = sorted(movies.year.unique(), reverse=True)
    f1, f2 = st.columns([1, 3])
    with f1:
        ysel = st.selectbox("연도", years, index=years.index(2024) if 2024 in years else 0, key="mv_year")
    top = movies[movies.year == ysel].groupby("movieNm").sales_eok.sum().sort_values(ascending=False).head(15)
    with f2:
        film = st.selectbox("그 해 주간 TOP10 매출 상위 영화", list(top.index), key="mv_film")
    mf = movies[movies.movieNm == film].sort_values("date")
    first = mf.iloc[0]
    peak = mf.loc[mf.scr_share.idxmax()]
    mm = st.columns(4)
    mm[0].metric("TOP10에 머문 기간", f"{len(mf)}주")
    mm[1].metric("최대 상영 스크린", f"{peak.scrnCnt:,.0f}개")
    mm[2].metric("최대 스크린 점유", f"{peak.scr_share:.0f}%")
    mm[3].metric("TOP10 누적 매출", f"{mf.sales_eok.sum():,.0f}억 원")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=mf.date, y=mf.scr_share, mode="lines+markers", name="스크린 점유(%)", line=dict(color=RED, width=2.6)))
    fig.add_trace(go.Scatter(x=mf.date, y=mf.salesShare, mode="lines+markers", name="매출 점유(%)", line=dict(color=PINK, width=2.6)))
    base_layout(fig, 360, f"{film}: 주별 스크린 점유 vs 매출 점유")
    fig.update_yaxes(title_text="%")
    st.plotly_chart(fig, use_container_width=True)
    st.markdown(
        f"**{film}**은(는) 주간 순위에 처음 오른 주({first.date:%Y.%m.%d}까지의 한 주)에 전국 스크린의 **{first.scr_share:.0f}%**에서 상영됐고, "
        f"그 주 매출 점유는 **{first.salesShare:.0f}%**였습니다. 스크린 점유가 매출 점유보다 높을수록 그 영화에 스크린이 많이 몰린 것입니다.")
    st.markdown('<div class="note">스크린 점유 = 영화가 상영된 스크린 수 ÷ 그 해 전국 스크린 수(한 스크린에서 여러 영화를 상영하므로 영화 5편의 합이 100%를 넘을 수 있음). '
                '매출 점유 = 그 주 전체 매출에서 이 영화가 차지한 비율. 2026년은 2025년 스크린 수 기준.</div>', unsafe_allow_html=True)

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
    st.markdown(
        f"- 2025년 관객은 코로나 이전 평균의 한국 영화 **{kr/PRE.한국관객만*100:.0f}%**, 외국 영화 **{fr/PRE.외국관객만*100:.0f}%**입니다. 한국 영화의 감소가 훨씬 큽니다.\n"
        f"- 한국 영화의 관객 점유는 코로나 이전 평균 {share_pre:.0f}%에서 2025년 {kr/p25.관객만*100:.0f}%로 낮아졌습니다.\n"
        f"- 2025년에는 전년 대비 한국 영화가 {(kr/kr24-1)*100:+.0f}%({kr24:,.0f}만 → {kr:,.0f}만 명), 외국 영화가 {(fr/fr24-1)*100:+.0f}%({fr24:,.0f}만 → {fr:,.0f}만 명)로 정반대로 움직였습니다. "
        "극장 관람 자체가 줄어든 것만으로는 이 차이를 설명하기 어렵고, 한국 영화 쪽의 흥행 부진이 큰 몫을 한다고 볼 수 있습니다.\n"
        "- 한국 영화 관객은 해마다 변동이 큽니다(2021년 1,822만 → 2024년 7,147만 → 2025년 4,358만 명). 몇몇 대작의 성패에 시장이 크게 좌우되는 구조로 보입니다.")
    st.markdown('<div class="note">자료: 영화진흥위원회 한국 영화산업 결산(관객 수). 한국·외국 영화별 개봉 편수나 100만 관객 영화 수는 확보한 자료에 없어 나누어 보지 못했습니다.</div>',
                unsafe_allow_html=True)

# ------------------------------------------------------------------ ⑥ 공급과 OTT
with tab6:
    idx = yr[["관객만", "개봉편수", "100만이상편수"]] / PRE[["관객만", "개봉편수", "100만이상편수"]] * 100
    st.markdown("#### 영화를 적게 만들어서 관객이 줄었을까?")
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
    st.markdown(
        f"- 2025년 개봉 편수는 코로나 이전 평균과 거의 같은데({PRE.개봉편수:,.0f}편 → {yr.loc[2025,'개봉편수']:,.0f}편), "
        f"관객은 {abs(yr.loc[2025,'관객만']/PRE.관객만-1)*100:.0f}% 줄었습니다.\n"
        f"- 다만 100만 명 이상 본 영화는 {PRE['100만이상편수']:.0f}편에서 {yr.loc[2025,'100만이상편수']:.0f}편으로 줄었습니다. "
        "영화를 적게 만들어서가 아니라, 많이 보는 영화가 줄었다는 뜻입니다.")

    st.markdown("#### OTT 이용률은 어떻게 변했나")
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
    st.markdown(
        f"OTT 이용률은 2016년 {yr.OTT이용률.iloc[0]:.0f}%에서 2025년 {yr.OTT이용률.iloc[-1]:.0f}%로 꾸준히 올랐습니다. 관객이 줄던 시기와 겹치지만, "
        "이 통계만으로 OTT 때문에 관객이 줄었다고 말할 수는 없습니다(비교 연도가 10개뿐이고 2019년에 조사 방식이 바뀌었습니다). "
        "다만 영진위 소비자 조사에서 극장 관람이 줄었다는 사람들은 그 이유로 'OTT에 볼만한 영화·시리즈가 많아서'(17.5%), "
        "'극장 개봉 후 OTT·VOD로 볼 수 있어서'(17.4%)를 꼽았습니다(탭 ⑦).")
    st.markdown('<div class="note">자료: 영화진흥위원회 전국극장조사·영화산업 결산, KOBIS, 방송통계포털 OTT 이용률. '
                '2026년은 연간 조사 전이라 제외했습니다.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ⑦ 소비자 조사
with tab7:
    st.markdown("#### 극장 관람이 줄었다는 소비자가 절반 가까이")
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

    st.markdown("#### 줄었다고 답한 사람들은 왜 줄였나")
    reasons = [("극장 관람비가 부담스러워서", 25.1), ("볼만한 영화가 없어서", 21.5),
               ("OTT에 볼만한 영화·시리즈가 많아서", 17.5), ("극장 개봉 후 OTT·VOD 등으로 볼 수 있어서", 17.4)]
    fig = go.Figure(go.Bar(y=[r[0] for r in reasons][::-1], x=[r[1] for r in reasons][::-1], orientation="h",
                           marker_color=[PINK, PINK, PINK, RED], text=[f"{r[1]}%" for r in reasons][::-1], textposition="outside"))
    base_layout(fig, 300, "극장 관람이 줄어든 이유(감소했다는 응답자 중 %)")
    fig.update_xaxes(range=[0, 32], ticksuffix="%")
    st.plotly_chart(fig, use_container_width=True)

    m = st.columns(3)
    m[0].metric("관람 빈도가 줄었다 / 늘었다", "45.8% / 12.1%")
    m[1].metric("적정하다고 본 티켓값 '8천~1만 원 미만'", "41.0%")
    m[2].metric("현재 일반관 티켓값", "1만 4천~1만 5천 원")
    st.markdown(
        "- 최근 1년 극장 관람이 직전 1년보다 줄었다는 응답이 **45.8%**로, 늘었다는 응답(12.1%)의 약 4배입니다.\n"
        "- 줄었다는 사람들이 꼽은 이유는 **관람비 부담(25.1%)**이 가장 많았고, **볼만한 영화가 없다(21.5%)**, **OTT 관련 이유(17.5%, 17.4%)**가 뒤를 이었습니다.\n"
        "- 소비자가 적정하다고 생각하는 가격은 8천~1만 원 미만(41.0%)으로, 현재 정가(1만 4천~1만 5천 원)와 차이가 큽니다. "
        "보고서는 코로나19 이후 가격 인상과 물가 상승이 겹치면서 극장 관람을 '선택적 지출'로 여기는 경향이 강해졌다고 설명합니다.\n"
        f"- 앞의 통계와 이어 보면 같은 방향입니다. 가격은 주말 정가 {fee_pre:,}원에서 {fee_now:,}원으로 올랐고(탭 ②), "
        "볼 영화는 한국 영화 관객과 100만 명 이상 본 영화 수가 크게 줄었으며(탭 ⑤, ⑥), OTT 이용률은 꾸준히 올랐습니다(탭 ⑥).")
    st.markdown('<div class="note">자료: 영화진흥위원회 「영화콘텐츠 소비트렌드 연구」 소비자 조사(2025년 10월 실시, 전국 만 14~69세 중 2024.10~2025.9에 극장·OTT 등으로 영화를 1편 이상 본 사람). '
                '영화를 한 편도 보지 않은 사람은 제외되고, 비교 대상은 코로나 이전이 아니라 직전 1년입니다. 소비자가 스스로 꼽은 이유라서 실제 영향의 크기를 뜻하지는 않습니다.</div>',
                unsafe_allow_html=True)

st.divider()
st.header("그래서, 관객은 왜 돌아오지 않는가?")
kr_pct, fr_pct = p25.한국관객만 / PRE.한국관객만 * 100, p25.외국관객만 / PRE.외국관객만 * 100
st.markdown(
    f"**1. 코로나19가 침체의 계기였습니다.** 주평균 매출이 {seg['코로나 이전']:,.0f}억 원에서 {seg['직격']:,.0f}억 원으로 떨어졌습니다. (탭 ①, ③)\n\n"
    f"**2. 그러나 거리두기가 풀린 뒤에도 관객은 돌아오지 않았습니다.** 매출은 코로나 이전의 {ratio_now:,.0f}% 수준에 머물렀고, 2025년 관객은 코로나 이전 평균의 {p25.관객만/PRE.관객만*100:.0f}%입니다. "
    "소비자의 45.8%는 최근 1년 극장 관람이 줄었다고 답했습니다. (탭 ①, ③, ⑦)\n\n"
    "**3. 소비자가 꼽은 이유와 통계가 같은 방향을 가리킵니다.** (탭 ②, ⑤, ⑥, ⑦)\n"
    f"- **관람 비용:** 주말 정가는 {fee_pre:,}원에서 {fee_now:,}원으로 {(fee_now/fee_pre-1)*100:.0f}% 올랐고, 소비자의 41.0%는 적정 가격으로 '8천~1만 원 미만'을 가장 많이 꼽았습니다. 관람비 부담이 감소 이유 1위(25.1%)였습니다. "
    f"할인 등을 반영한 평균 결제가는 물가를 고려하면 {(p25.실질관람료/PRE.실질관람료-1)*100:+.0f}%로 덜 올랐지만, 체감하는 가격은 정가에 가깝습니다.\n"
    f"- **볼 만한 영화:** 2025년 관객은 한국 영화가 코로나 이전의 {kr_pct:.0f}%, 외국 영화가 {fr_pct:.0f}%이고, 100만 명 이상 본 영화는 {PRE['100만이상편수']:.0f}편에서 {p25['100만이상편수']:.0f}편으로 줄었습니다. '볼만한 영화가 없다'는 응답이 21.5%였습니다.\n"
    f"- **OTT:** 이용률은 {yr.OTT이용률.iloc[0]:.0f}%에서 {yr.OTT이용률.iloc[-1]:.0f}%로 올랐고, OTT에 볼 것이 많거나 개봉 후 OTT·VOD로 볼 수 있어서 극장을 덜 간다는 응답이 각각 17.5%, 17.4%였습니다.\n\n"
    "**4. 극장 시설(스크린)은 주된 설명이 아닙니다.** 스크린 수는 그대로이고, 스크린 몰아주기가 코로나 이후 더 심해졌다는 증거도 없습니다. (탭 ④)\n\n"
    "**결론:** 코로나19로 끊긴 극장 관람 습관이 거리두기 해제 뒤에도 돌아오지 않았고, 그 배경에는 정가 인상과 물가 상승이 겹친 관람 비용 부담, "
    "볼 만한 영화(특히 한국 영화)의 부족, OTT·VOD로의 대체가 함께 작용한 것으로 보입니다.")
st.markdown('<div class="note">통계(탭 ①~⑥)는 추세를 나란히 비교한 것이고 소비자 조사(탭 ⑦)는 응답자가 직접 꼽은 이유입니다. 각 요인이 관객 감소에 얼마나 기여했는지 수치로 나누지는 못했습니다.</div>',
            unsafe_allow_html=True)

st.divider()
st.caption("산업데이터시각화 개인 프로젝트 · 데이터: KOBIS, 영화진흥위원회, 질병관리청, 통계청, 방송통계포털 · "
           "AI 활용: Claude로 분석 코드·차트·대시보드 초안을 작성하고 결과 확인과 해석은 직접 검토")
