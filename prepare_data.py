"""원본(KOBIS 주간 TOP10, 질병관리청 확진자, 극장조사 요약)을 앱용 CSV 3개로 만듭니다.
실행: python prepare_data.py  (weekly_boxoffice.csv, 코로나 확진 xlsx가 같은 폴더에 있어야 함)
결과: data/weekly.csv, data/yearly.csv, data/hikes.csv, data/world.csv(해외 비교, 손으로 정리한 표)  -> app.py 와 같은 저장소에 올립니다."""
import os
import numpy as np
import pandas as pd

SRC_WEEKLY = "weekly_boxoffice.csv"
SRC_CASES = "코로나바이러스감염증-19_확진환자_발생현황_230904_최종v2.xlsx"
os.makedirs("data", exist_ok=True)

# ---- 연도별(공식 영화산업 결산 + 전국극장조사 + OTT + CPI) ----
Y = list(range(2016, 2026))
yearly = pd.DataFrame({
    "year": Y,
    "매출억": [17432, 17566, 18140, 19140, 5104, 5845, 11602, 12614, 11945, 10470],
    "관객만": [21702, 21987, 21639, 22668, 5952, 6053, 11281, 12514, 12313, 10609],
    "한국관객만": [11655, 11390, 11015, 11562, 4046, 1822, 6279, 6075, 7147, 4358],
    "외국관객만": [10047, 10597, 10624, 11106, 1906, 4231, 5001, 6438, 5165, 6251],
    "개봉편수": [1520, 1621, 1646, 1739, 1692, 1637, 1643, 1410, 1344, 1634],
    "실질개봉편수": [578, 620, 728, 647, 578, 704, 641, 550, 548, 583],
    "스크린수": [2575, 2766, 2937, 3079, 3015, 3254, 3322, 3371, 3296, 3154],
    "CPI(2020=100)": [95.783, 97.645, 99.086, 99.466, 100.0, 102.5, 107.72, 111.59, 114.18, 116.61],
    "100만이상편수": [50, 55, 52, 49, 15, 17, 23, 24, 27, 27],
    "OTT이용률": [27.1, 36.1, 42.7, 52.0, 66.3, 69.5, 72.0, 77.0, 79.2, 81.8],
})
yearly["평균관람료"] = yearly["매출억"] * 1e8 / (yearly["관객만"] * 1e4)
yearly["실질관람료"] = yearly["평균관람료"] / (yearly["CPI(2020=100)"] / 100)
yearly["스크린당관객만"] = yearly["관객만"] / yearly["스크린수"]
yearly.round(3).to_csv("data/yearly.csv", index=False, encoding="utf-8-sig")

# ---- 관람료 정가 인상(CGV 일반 2D, 공지·언론 보도로 날짜·금액 확인) ----
pd.DataFrame({
    "date": ["2016-03-03", "2018-04-11", "2020-10-26", "2021-04-02", "2022-04-04"],
    "주중": [9000, 10000, 12000, 13000, 14000],
    "주말": [10000, 11000, 13000, 14000, 15000],
}).to_csv("data/hikes.csv", index=False, encoding="utf-8-sig")

# ---- 주간 ----
d = pd.read_csv(SRC_WEEKLY, dtype=str)
for c in ["rank", "salesAmt", "salesShare", "audiCnt", "scrnCnt"]:
    d[c] = pd.to_numeric(d[c])
d["date"] = pd.to_datetime(d["date"], format="%Y%m%d")
g = d.groupby("date")
wk = pd.DataFrame({
    "top_sales": g.salesAmt.sum(), "top_share": g.salesShare.sum(), "top_aud": g.audiCnt.sum(),
    "top1_share": d[d["rank"] == 1].set_index("date").salesShare,
    "top1_scrn": d[d["rank"] == 1].set_index("date").scrnCnt,
})
wk["sales_eok"] = wk.top_sales / (wk.top_share / 100) / 1e8      # 시장 전체 주간 매출 추정(억 원)
wk["aud_man"] = wk.top_aud / (wk.top_share / 100) / 1e4         # 추정 관객(만 명)
wk["price"] = wk.top_sales / wk.top_aud                         # TOP10 평균 결제가(원)
wk["year"] = wk.index.year
wk["woy"] = (wk.index.dayofyear - 1) // 7 + 1
# 코로나 이전 기준 = 2016~2019년 같은 주차 평균 (한 해만 쓰면 설·추석 위치 때문에 흔들림)
base = wk[wk.year.between(2016, 2019)].groupby("woy").sales_eok.mean()
wk["vs_base"] = wk.sales_eok.values / base.reindex(wk.woy).values * 100
tot = dict(zip(yearly.year, yearly.스크린수)); tot[2026] = tot[2025]
wk["top1_scr_share"] = wk.top1_scrn / wk.year.map(tot) * 100

x = pd.read_excel(SRC_CASES, sheet_name=0, header=None, skiprows=6).iloc[:, :2]
x.columns = ["date", "cases"]
x["date"] = pd.to_datetime(x["date"], errors="coerce")
x = x.dropna(subset=["date"])
x["cases"] = pd.to_numeric(x["cases"], errors="coerce").fillna(0)
x["week_end"] = x.date + pd.to_timedelta(6 - x.date.dt.weekday, unit="D")
wk["cases"] = x.groupby("week_end").cases.sum().reindex(wk.index).fillna(0)
wk.loc[wk.index > "2023-09-03", "cases"] = np.nan                # 확진자 자료는 2023-09까지

out = wk[["sales_eok", "aud_man", "price", "vs_base", "top1_share", "top1_scr_share", "cases"]].round(3)
out.index.name = "date"
out.to_csv("data/weekly.csv", encoding="utf-8-sig")
print(out.shape, out.index.min().date(), out.index.max().date())

# ---- 영화별 주간 기록(영화 고르기용) ----
d["year"] = d.date.dt.year
mv = pd.DataFrame({
    "date": d.date, "movieNm": d.movieNm, "rank": d["rank"],
    "sales_eok": d.salesAmt / 1e8, "salesShare": d.salesShare,
    "scrnCnt": d.scrnCnt, "scr_share": d.scrnCnt / d.year.map(tot) * 100,
    "aud_man": d.audiCnt / 1e4, "year": d.year,
})
mv.round(3).to_csv("data/movies.csv", index=False, encoding="utf-8-sig")
print(mv.shape)
