# Sources (checked 7 December 2026)

- Almgren, R. & Chriss, N. (2000) "Optimal execution of portfolio transactions", Journal of Risk 3(2):5-39. Trajectory eq. (17), kappa eq. (16)-(19), worked example section 3.4: https://www.smallake.kr/wp-content/uploads/2016/03/optliq.pdf (preprint)
- Johnson, B. (2010) Algorithmic Trading & DMA, 4Myeloma Press, ch. 5 (impact-driven, cost-driven and opportunistic algorithms), ch. 9 (execution tactics).
- Cartea, Jaimungal & Penalva (2015) Algorithmic and High-Frequency Trading, Cambridge UP, ch. 6-9 (optimal execution, limit vs market orders, targeting volume).
- Kissell, R. (2013) The Science of Algorithmic Trading and Portfolio Management, Academic Press, ch. 8 (algorithmic decision making).
- Bialkowski, Darolles & Le Fol (2008) "Improving VWAP strategies: a dynamic volume approach", J. Banking & Finance 32(9):1709-1722.
- Nasdaq Closing Cross FAQ (closing cross share of volume, cut-offs): https://www.nasdaqtrader.com/content/productsservices/Trading/ClosingCrossfaq.pdf
- Binance spot filters and iceberg rules: https://developers.binance.com/docs/binance-spot-api-docs/filters
- Zerodha iceberg orders (NSE slicing under freeze quantity): https://support.zerodha.com/category/trading-and-markets/charts-and-orders/order/articles/iceberg-orders

Participation ranges (5-20%) and the volume-profile recipe are practitioner
conventions, not rules. The scheduler's self-test reproduces Almgren & Chriss's
worked example and their closed-form expected cost and variance (eq. 20).
