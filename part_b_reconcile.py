# pandas does half-even rounding while SQL rounds half away from zero.
# SQL/Pandas reconciliation uses a 0.01 tolerance plus machine epsilon:
# abs(a-b) <= 0.01 + 1e-9. A plain <= 0.01 is therefore slightly too strict.
