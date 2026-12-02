"""극장은 그대로, 관객은 반토막 - 코로나 이후 한국 영화시장 침체 분석 대시보드
데이터: KOBIS 주간 박스오피스 TOP10(2016~), 영화진흥위원회 전국극장조사·영화산업 결산,
        질병관리청 확진환자 발생현황, 통계청 CPI, 방송통계포털 OTT 이용률
"""
from datetime import date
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
    return w, y, h


wk, yr, hikes = load()

# 변화점 탐지로 나눈 구간(주간 시장 매출의 평균 수준이 바뀐 곳)
SEGMENTS = [("2016-01-03", "2020-02-02", "코로나 이전"), ("2020-02-09", "2021-05-16", "직격"),
            ("2021-05-23", "2022-05-01", "회복 중"), ("2022-05-08", "2022-08-21", "반짝 회복"),
            ("2022-08-28", "2026-11-29", "정체")]
EVENTS = [("2020-02-09", "코로나19 확산"), ("2021-07-12", "수도권 4단계"), ("2022-04-18", "거리두기 전면 해제")]
CUT = pd.Timestamp("2022-04-18")

METRICS = {"시장 매출(억 원/주)": ("sales_eok", "억 원"), "관객 수(만 명/주)": ("aud_man", "만 명"),
           "평균 결제가(원)": ("price", "원")}


def base_layout(fig, height=430, title=None):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50 if title else 20, b=10),
                      paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(family="Pretendard, sans-serif", size=13, color=DARK),
                      legend=dict(orientation="h", y=1.1, x=0), title=dict(text=title, x=0, font=dict(size=16)))
    fig.update_xaxes(showgrid=False, linecolor="#DDD")
    fig.update_yaxes(gridcolor="#EEE", zeroline=False)
    return fig


def vline(fig, x, label):
    fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=1, yref="paper", line=dict(color=GRAY, width=1, dash="dot"))
    fig.add_annotation(x=x, y=1, yref="paper", text=label, showarrow=False, textangle=-90,
                       xanchor="right", yanchor="top", font=dict(size=11, color="#666"))


# ------------------------------------------------------------------ 머리글 + 입력 위젯
st.title("🎬 극장은 그대로, 관객은 반토막")
st.markdown('<div class="sub">코로나가 끝난 지 4년, 한국 영화관객은 왜 2019년의 절반일까? '
            '이변 시점을 찾고 가격·감염병·스크린 몰아주기·공급을 하나씩 확인합니다.</div>', unsafe_allow_html=True)

c1, c2, c3 = st.columns([2.2, 1.6, 1.2])
with c1:
    lo, hi = wk.index.min().date(), wk.index.max().date()
    period = st.slider("분석 기간", min_value=lo, max_value=hi, value=(date(2019, 1, 1), hi), format="YYYY.MM")
with c2:
    metric_label = st.radio("지표", list(METRICS), horizontal=True)
with c3:
    mode = st.radio("값 표시", ["실제 값", "2019년 같은 주 대비 %"], horizontal=False)

col, unit = METRICS[metric_label]
sel = wk.loc[pd.Timestamp(period[0]):pd.Timestamp(period[1])]
if sel.empty:
    st.warning("선택한 기간에 데이터가 없습니다. 기간을 넓혀 주세요.")
    st.stop()

# 선택 기간 요약 숫자 (기간·지표를 바꾸면 함께 바뀝니다)
avg_sales = sel.sales_eok.mean()
vs = sel.vs2019.mean()
price = sel.price.mean()
covid_peak = sel.cases.max() if sel.cases.notna().any() else np.nan
k = st.columns(4)
k[0].markdown(f'<div class="kpi"><span>선택 기간 주평균 시장 매출</span><b>{avg_sales:,.0f}억 원</b></div>', unsafe_allow_html=True)
k[1].markdown(f'<div class="kpi"><span>2019년 같은 주 대비</span><b>{vs:,.0f}%</b></div>', unsafe_allow_html=True)
k[2].markdown(f'<div class="kpi"><span>TOP10 평균 결제가</span><b>{price:,.0f}원</b></div>', unsafe_allow_html=True)
k[3].markdown('<div class="kpi"><span>주간 확진자 최고치</span><b>' +
              (f"{covid_peak/1e4:,.0f}만 명" if covid_peak == covid_peak else "자료 없음") + '</b></div>',
              unsafe_allow_html=True)
st.write("")

tab1, tab2, tab3, tab4 = st.tabs(["① 이변: 언제 무너졌나", "② 가격은 얼마나 올랐나", "③ 감염병으로 설명되나", "④ 스크린·공급·OTT"])

# ------------------------------------------------------------------ ① 이변
with tab1:
    fig = go.Figure()
    if mode == "실제 값":
        yv = sel[col]
        ylab = f"{metric_label}"
    else:
        # 같은 주 대비 %: 지표별로 2019년 같은 주차 값과 비교
        b19 = wk[wk.index.year == 2019]
        b19 = b19.assign(woy=(b19.index.dayofyear - 1) // 7 + 1).set_index("woy")[col]
        woy = (sel.index.dayofyear - 1) // 7 + 1
        yv = pd.Series(sel[col].values / b19.reindex(woy).values * 100, index=sel.index)
        ylab = f"{metric_label} · 2019년 같은 주=100"
    fig.add_trace(go.Scatter(x=sel.index, y=yv, mode="lines", name=metric_label, line=dict(color=RED, width=2)))
    if mode == "실제 값" and col == "sales_eok":
        for a, b, name in SEGMENTS:
            s = wk.loc[a:b, "sales_eok"]
            a0, b0 = max(pd.Timestamp(a), sel.index.min()), min(pd.Timestamp(b), sel.index.max())
            if a0 >= b0:
                continue
            fig.add_shape(type="line", x0=a0, x1=b0, y0=s.mean(), y1=s.mean(), line=dict(color=DARK, width=1.6, dash="dash"))
            fig.add_annotation(x=a0 + (b0 - a0) / 2, y=s.mean(), text=f"{name} {s.mean():,.0f}억", showarrow=False,
                               yshift=14, font=dict(size=11, color=DARK))
    if mode != "실제 값":
        fig.add_shape(type="line", x0=sel.index.min(), x1=sel.index.max(), y0=100, y1=100, line=dict(color=DARK, dash="dash", width=1))
    for d_, lab in EVENTS:
        if sel.index.min() <= pd.Timestamp(d_) <= sel.index.max():
            vline(fig, d_, lab)
    base_layout(fig, 460)
    fig.update_yaxes(title_text=ylab)
    st.plotly_chart(fig, use_container_width=True)
    pre = wk.loc["2016-01-03":"2020-02-02", "sales_eok"].mean()
    post = wk.loc["2022-08-28":, "sales_eok"].mean()
    st.markdown(f"**이변 시점은 2020년 2월이 아니라 2022년 8월입니다.** 2022년 5~8월에 매출이 378억 원까지 반짝 돌아왔지만, "
                f"그 뒤 주평균은 **{post:,.0f}억 원**으로 코로나 이전({pre:,.0f}억 원)의 **{post/pre*100:,.0f}%** 수준에서 멈췄습니다.")
    st.markdown('<div class="note">시장 매출 = KOBIS 주간 TOP10 매출 ÷ TOP10 매출점유율(공식 연간 결산과 오차 약 3% 이내 확인). '
                '점선은 평균 수준이 바뀐 구간(변화점 탐지). 2026년은 11월 말까지.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ② 가격
with tab2:
    pm = st.radio("가격 기준", ["명목(그때 가격)", "실질(물가 반영, 2020년 가격)"], horizontal=True, key="pm")
    left, right = st.columns(2)
    with left:
        ycol = "평균관람료" if pm.startswith("명목") else "실질관람료"
        yy = yr[ycol]
        fig = go.Figure(go.Bar(x=yy.index.astype(str), y=yy.values, marker_color=[RED if i in (2019, 2025) else PINK for i in yy.index],
                               text=[f"{v:,.0f}" for v in yy.values], textposition="outside"))
        base_layout(fig, 400, "연도별 평균 관람료(원)")
        fig.update_yaxes(range=[6000, yy.max() * 1.1])
        st.plotly_chart(fig, use_container_width=True)
    with right:
        s = sel.price.rolling(13, min_periods=4).mean()
        fig = go.Figure()
        ends = list(hikes.date) + [wk.index.max() + pd.Timedelta(days=7)]
        for i, r in hikes.iterrows():
            fig.add_trace(go.Scatter(x=[r.date, ends[i + 1]], y=[r.주말, r.주말], mode="lines", line=dict(color=RED, width=3),
                                     name="주말 정가", showlegend=i == 0))
            fig.add_trace(go.Scatter(x=[r.date, ends[i + 1]], y=[r.주중, r.주중], mode="lines", line=dict(color=PINK, width=3),
                                     name="주중 정가", showlegend=i == 0))
        fig.add_trace(go.Scatter(x=s.index, y=s.values, mode="lines", line=dict(color=DARK, width=2.4), name="실제 평균 결제가(13주 평균)"))
        fig.update_xaxes(range=[sel.index.min(), sel.index.max()])
        base_layout(fig, 400, "정가 vs 실제 결제가(원)")
        st.plotly_chart(fig, use_container_width=True)
    p19, p25 = yr.loc[2019], yr.loc[2025]
    st.markdown(f"**가격은 올랐지만 물가를 빼면 거의 제자리입니다.** 명목 평균 관람료는 2019년 {p19.평균관람료:,.0f}원 → 2025년 {p25.평균관람료:,.0f}원"
                f"(+{(p25.평균관람료/p19.평균관람료-1)*100:.0f}%)이지만, 실질 기준으로는 {(p25.실질관람료/p19.실질관람료-1)*100:+.1f}%입니다. "
                "정가 인상 폭에 비해 실제 결제가가 훨씬 낮은 것은 할인·조조·쿠폰 때문으로 보입니다.")
    st.markdown('<div class="note">정가: CGV 일반 2D 관람료 인상 일자표(조사 자료). 실제 결제가: KOBIS TOP10 매출÷관객. 연도별: 영진위 결산 매출÷관객, 통계청 CPI.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ③ 감염병
with tab3:
    cv = wk.loc["2020-02-09":"2023-09-03"].dropna(subset=["vs2019"])
    cv = cv[(cv.index >= sel.index.min()) & (cv.index <= sel.index.max())]
    if len(cv) < 8:
        st.info("이 탭은 확진자 자료가 있는 2020.2~2023.9 구간을 포함하도록 기간을 넓혀 주세요.")
    else:
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Scatter(x=cv.index, y=cv.cases.clip(lower=1), fill="tozeroy", name="주간 확진자(왼쪽, 로그)",
                                 line=dict(color=PINK, width=1.2), fillcolor="rgba(255,141,153,.25)"), secondary_y=False)
        fig.add_trace(go.Scatter(x=cv.index, y=cv.vs2019, name="매출(2019 같은 주=100, 오른쪽)", line=dict(color=RED, width=2.4)),
                      secondary_y=True)
        fig.update_yaxes(type="log", secondary_y=False, range=[2.5, 6.8], title_text="주간 확진자(명)")
        fig.update_yaxes(secondary_y=True, range=[0, 130], title_text="매출 지수", showgrid=False)
        if cv.index.min() <= CUT <= cv.index.max():
            vline(fig, CUT, "2022.4.18 거리두기 전면 해제")
        base_layout(fig, 430)
        st.plotly_chart(fig, use_container_width=True)

        def spearman(d):
            d = d.dropna(subset=["cases", "vs2019"])
            if len(d) < 6:
                return np.nan
            return np.log10(d.cases + 1).rank().corr(d.vs2019.rank())

        before, after = cv[cv.index < CUT], cv[cv.index >= CUT]
        m = st.columns(3)
        m[0].metric("확진자-매출 상관(전체 선택 구간)", f"{spearman(cv):.2f}")
        m[1].metric("거리두기 해제 전", "-" if np.isnan(spearman(before)) else f"{spearman(before):.2f}")
        m[2].metric("거리두기 해제 후", "-" if np.isnan(spearman(after)) else f"{spearman(after):.2f}")
        st.markdown("**감염병은 시작과 회복 속도는 설명하지만, 2022년 4월 이후의 정체는 설명하지 못합니다.** "
                    "해제 뒤에는 확진자가 다시 폭증(2022년 7~8월 주평균 64만 명)해도 매출이 2019년의 80% 수준까지 올랐고, 연동성이 사라집니다.")
        st.markdown('<div class="note">상관 = 스피어만 순위상관(로그 확진자 vs 2019년 같은 주 대비 매출). '
                    '기간을 바꾸면 선택한 구간 안에서 다시 계산됩니다.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ④ 스크린·공급·OTT
with tab4:
    y0, y1 = st.select_slider("연도 범위", options=list(yr.index), value=(2016, 2025), key="yr_rng")
    ys = yr.loc[y0:y1]
    left, right = st.columns(2)
    with left:
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Bar(x=ys.index.astype(str), y=ys.스크린당관객만, name="스크린당 관객(만 명)",
                             marker_color=[RED if i in (2019, 2025) else PINK for i in ys.index],
                             text=[f"{v:.1f}" for v in ys.스크린당관객만], textposition="outside"), secondary_y=False)
        fig.add_trace(go.Scatter(x=ys.index.astype(str), y=ys.스크린수, name="전국 스크린 수(개)", mode="lines+markers",
                                 line=dict(color=DARK, width=2)), secondary_y=True)
        fig.update_yaxes(range=[0, 11], secondary_y=False)
        fig.update_yaxes(range=[0, 4000], secondary_y=True, showgrid=False)
        base_layout(fig, 400, "스크린은 그대로, 스크린당 관객은 절반")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        t1 = wk[wk.index.year.isin(range(max(y0, 2016), min(y1, 2025) + 1))]
        g = t1.groupby(t1.index.year).agg(매출점유=("top1_share", "mean"), 스크린점유=("top1_scr_share", "mean"))
        fig = go.Figure()
        fig.add_trace(go.Bar(x=g.index.astype(str), y=g.매출점유, name="1위 영화 매출 점유(%)", marker_color=PINK))
        fig.add_trace(go.Bar(x=g.index.astype(str), y=g.스크린점유, name="1위 영화 스크린 점유(%)", marker_color=RED))
        fig.update_layout(barmode="group")
        base_layout(fig, 400, "1위 영화는 매출보다 스크린을 더 가져간다")
        st.plotly_chart(fig, use_container_width=True)
    ratio = (g.스크린점유 / g.매출점유)
    st.markdown(f"**스크린 몰아주기는 있지만 새로 생긴 현상은 아닙니다.** 1위 영화의 (스크린 점유 ÷ 매출 점유)는 "
                f"{ratio.index[0]}년 {ratio.iloc[0]:.2f}배 → {ratio.index[-1]}년 {ratio.iloc[-1]:.2f}배입니다. "
                "스크린당 관객이 절반으로 준 것은 극장이 줄지 않았는데 관객이 줄었다는 뜻입니다.")

    left, right = st.columns(2)
    with left:
        idx = ys[["관객만", "개봉편수", "실질개봉편수", "100만이상편수"]] / yr.loc[2019, ["관객만", "개봉편수", "실질개봉편수", "100만이상편수"]] * 100
        names = {"관객만": "관객 수", "개봉편수": "개봉 편수", "실질개봉편수": "실질 개봉 편수", "100만이상편수": "100만 이상 영화 편수"}
        cols = {"관객만": RED, "개봉편수": GRAY, "실질개봉편수": DARK, "100만이상편수": PINK}
        fig = go.Figure()
        for c in idx.columns:
            fig.add_trace(go.Scatter(x=idx.index.astype(str), y=idx[c], mode="lines+markers", name=names[c], line=dict(color=cols[c], width=2.4)))
        base_layout(fig, 400, "공급 지표(2019년=100)")
        fig.update_yaxes(range=[0, 130])
        st.plotly_chart(fig, use_container_width=True)
    with right:
        a19 = yr.loc[2019, "관객만"]
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Scatter(x=ys.index.astype(str), y=ys.OTT이용률, name="OTT 이용률(%, 왼쪽)", mode="lines+markers",
                                 line=dict(color=GRAY, width=2.6)), secondary_y=False)
        fig.add_trace(go.Scatter(x=ys.index.astype(str), y=ys.관객만 / a19 * 100, name="관객 지수(2019=100, 오른쪽)", mode="lines+markers",
                                 line=dict(color=RED, width=2.6)), secondary_y=True)
        fig.update_yaxes(range=[0, 100], secondary_y=False)
        fig.update_yaxes(range=[0, 125], secondary_y=True, showgrid=False)
        base_layout(fig, 400, "OTT 이용률 vs 관객")
        st.plotly_chart(fig, use_container_width=True)
    st.markdown("**개봉 편수는 6~10% 줄었는데 관객과 흥행작은 절반으로 줄었습니다.** OTT 이용률은 같은 시기에 꾸준히 올랐지만 "
                "연도별 10개 점이라 상관이 있어도 원인을 증명하지 못합니다(2019년 조사 기준 개편 포함).")
    st.markdown('<div class="note">자료: 영화진흥위원회 전국극장조사·영화산업 결산, KOBIS, 방송통계포털 OTT 이용률. '
                '2026년은 조사 전이라 연간 비교에서 제외.</div>', unsafe_allow_html=True)

st.divider()
st.caption("산업데이터시각화 개인 프로젝트 · 데이터: KOBIS, 영화진흥위원회, 질병관리청, 통계청, 방송통계포털 · "
           "AI 활용: Claude로 분석 코드·차트·대시보드 초안을 작성하고 결과 확인과 해석은 직접 검토")
