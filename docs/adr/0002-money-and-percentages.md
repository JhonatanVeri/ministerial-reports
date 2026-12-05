# ADR 0002: Integers for money, basis points for percentages

**Status:** accepted · Money is stored as integer COP and percentages as basis points (1000 = 10.00 %).
`percent_amount` rounds **down** to the configured step (6,110,700 → 611,000 with step 1,000), which
reproduces the client's October sample. No floating point anywhere in the calculations. Percentages,
rounding and the deadline day are parameters with validity dates and per-church overrides, so changing
them never rewrites closed months.
