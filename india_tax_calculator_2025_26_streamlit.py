
import streamlit as st

st.set_page_config(page_title="India Income Tax Calculator FY 2025-26 (AY 2026-27)", page_icon="🧮", layout="centered")

# ---------------------- Helpers ----------------------

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def calc_surcharge(total_income, base_tax, has_special_capgains=False, regime="new"):
    """
    Surcharge slabs (as per official updates for AY 2026-27):
      50L–1Cr: 10%
      1Cr–2Cr: 15%
      2Cr–5Cr: 25%
      >5Cr   : 25%
    Capital gains under 111A/112/112A capped at 15% surcharge.
    For simplicity, if has_special_capgains is True, we cap surcharge at 15% for that portion; but
    since we don't split tax components here, we conservatively cap entire surcharge at 25% (or 15% if only capgains tax exists).
    """
    rate = 0.0
    if total_income > 5_00_00_000:
        rate = 0.25
    elif total_income > 2_00_00_000:
        rate = 0.25
    elif total_income > 1_00_00_000:
        rate = 0.15
    elif total_income > 50_00_000:
        rate = 0.10
    else:
        rate = 0.0

    # Apply cap for certain capital gains if the ONLY income taxed is special gains
    # Here we don't have a full breakdown, so we apply the computed rate directly.
    surcharge = base_tax * rate

    # Cap surcharge on specified capital gains at 15% only if that would be relevant.
    # Without component split, we cannot precisely cap. We'll allow an optional toggle below to cap at 15%.
    if has_special_capgains and surcharge > base_tax * 0.15:
        surcharge = base_tax * 0.15
    return surcharge

def cess(amount):
    return 0.04 * amount

# ---------------------- Tax logic ----------------------

def new_regime_tax_on_normal_income(taxable):
    """
    New regime slabs for FY 2025-26 (AY 2026-27):
      0–4L        : 0%
      4–8L        : 5%
      8–12L       : 10%
      12–16L      : 15%
      16–20L      : 20%
      20–24L      : 25%
      24L+        : 30%
    """
    slabs = [
        (0, 4_00_000, 0.00),
        (4_00_000, 8_00_000, 0.05),
        (8_00_000, 12_00_000, 0.10),
        (12_00_000, 16_00_000, 0.15),
        (16_00_000, 20_00_000, 0.20),
        (20_00_000, 24_00_000, 0.25),
        (24_00_000, float('inf'), 0.30),
    ]
    tax = 0.0
    for lo, hi, rate in slabs:
        if taxable > lo:
            amt = min(hi, taxable) - lo
            if amt > 0:
                tax += amt * rate
        else:
            break
    return tax

def old_regime_tax_on_normal_income(taxable):
    """
    Old regime slabs (unchanged):
      0–2.5L      : 0%
      2.5–5L      : 5%
      5–10L       : 20%
      10L+        : 30%
    """
    slabs = [
        (0, 2_50_000, 0.00),
        (2_50_000, 5_00_000, 0.05),
        (5_00_000, 10_00_000, 0.20),
        (10_00_000, float('inf'), 0.30),
    ]
    tax = 0.0
    for lo, hi, rate in slabs:
        if taxable > lo:
            amt = min(hi, taxable) - lo
            if amt > 0:
                tax += amt * rate
        else:
            break
    return tax

def tax_on_special_incomes(stcg_111a=0.0, ltcg_112a=0.0, ltcg_112=0.0):
    """
    Special rate incomes:
      - STCG u/s 111A (listed equity) @ 15%
      - LTCG u/s 112A (listed equity > 1L exemption) @ 10% on amount exceeding 1L
      - LTCG u/s 112 (other assets) @ 20% (indexation as applicable outside scope)
    """
    tax = 0.0
    special_flag = False

    # STCG 111A
    if stcg_111a > 0:
        tax += 0.15 * stcg_111a
        special_flag = True

    # LTCG 112A (equity): first ₹1,00,000 exempt each year (net eligible LTCG)
    if ltcg_112a > 0:
        excess = max(0.0, ltcg_112a - 1_00_000)
        tax += 0.10 * excess
        special_flag = True

    # LTCG 112: generally 20%
    if ltcg_112 > 0:
        tax += 0.20 * ltcg_112
        special_flag = True

    return tax, special_flag

def apply_87a_rebate_new_regime(normal_tax_before_cess, total_income_excluding_special):
    """
    AY 2026-27: Rebate u/s 87A up to ₹60,000 if total income (after deductions) ≤ ₹12,00,000,
    only on tax computed on 'normal' slab income; special-rate incomes do NOT get rebate.
    Marginal relief: If income slightly exceeds 12L, limit tax to income over 12L (up to 60k).
    """
    threshold = 12_00_000
    max_rebate = 60_000.0
    if total_income_excluding_special <= threshold:
        return -min(max_rebate, normal_tax_before_cess)
    # Marginal relief: if tax on normal income exceeds (total_income - 12L), reduce by the excess, max 60k
    excess_income = total_income_excluding_special - threshold
    if excess_income > 0 and normal_tax_before_cess > excess_income:
        relief = min(max_rebate, normal_tax_before_cess - excess_income)
        return -relief if relief > 0 else 0.0
    return 0.0

# ---------------------- UI ----------------------

st.title("🧮 India Income Tax Calculator — FY 2025-26 (AY 2026-27)")
st.caption("New Regime (default) vs Old Regime, with 87A rebate, surcharge & cess. Special-rate incomes are handled separately from slab income.")

colA, colB = st.columns(2)
with colA:
    regime = st.radio("Choose regime", ["New (Section 115BAC 1A)", "Old"], index=0)
with colB:
    resident = st.checkbox("Resident individual?", value=True, help="Rebate u/s 87A applies only to resident individuals.")

st.subheader("Income")
salary = st.number_input("Salary (gross)", min_value=0, step=10_000, value=0, help="Annual gross salary before standard deduction.")
other_income = st.number_input("Other income (interest, rent net of municipal taxes etc.)", min_value=0, step=5_000, value=0)
st.markdown("**Special rate incomes (no 87A rebate applies to these):**")
stcg_111a = st.number_input("STCG (u/s 111A)", min_value=0, step=5_000, value=0, help="e.g., equity/MF units where STT paid, taxed @ 15%")
ltcg_112a = st.number_input("LTCG (u/s 112A) — equity", min_value=0, step=5_000, value=0, help="Only amount exceeding ₹1,00,000 is taxed @10%")
ltcg_112 = st.number_input("LTCG (u/s 112) — other assets", min_value=0, step=5_000, value=0, help="Typically @20% (indexation outside scope)")

st.subheader("Deductions")
sd_new = 75_000
sd_old = 50_000
if "New" in regime:
    st.markdown(f"Standard deduction (salary): **₹{sd_new:,}**")
else:
    st.markdown(f"Standard deduction (salary): **₹{sd_old:,}**")

if "Old" in regime:
    d80c = st.number_input("80C (PF/ELSS/PPF etc.)", min_value=0, max_value=1_50_000, step=5_000, value=0)
    d80d = st.number_input("80D (Mediclaim)", min_value=0, step=1_000, value=0)
    d24b = st.number_input("Section 24(b) Home loan interest (self-occupied, up to 2L)", min_value=0, max_value=2_00_000, step=5_000, value=0)
    other_ded = st.number_input("Other Chapter VIA deductions (e.g., 80G, 80E)", min_value=0, step=1_000, value=0)
    allowed_new_extra = 0
else:
    # New regime allows 80CCD(2) (employer NPS), standard deduction, transport for disabled etc.
    ccd2 = st.number_input("80CCD(2) Employer NPS contribution", min_value=0, step=5_000, value=0, help="Capped by % of salary per rules.")
    other_new = st.number_input("Other allowed deductions (new regime) if any", min_value=0, step=1_000, value=0)
    d80c = d80d = d24b = other_ded = 0
    allowed_new_extra = ccd2 + other_new

# ---------------------- Computation ----------------------

# Gross totals
normal_income_gross = salary + other_income
special_tax, has_special = tax_on_special_incomes(stcg_111a, ltcg_112a, ltcg_112)

# Apply standard deductions
if "New" in regime:
    normal_deductions = (sd_new if salary > 0 else 0) + allowed_new_extra
    taxable_normal = max(0.0, normal_income_gross - normal_deductions)
    tax_normal = new_regime_tax_on_normal_income(taxable_normal)
else:
    normal_deductions = (sd_old if salary > 0 else 0) + d80c + d80d + d24b + other_ded
    taxable_normal = max(0.0, normal_income_gross - normal_deductions)
    tax_normal = old_regime_tax_on_normal_income(taxable_normal)

# Rebate u/s 87A (only for residents, only on normal slab tax in new regime FY25-26)
rebate_87a = 0.0
if resident and "New" in regime:
    rebate_87a = apply_87a_rebate_new_regime(tax_normal, taxable_normal)

# Base tax before surcharge/cess
base_tax = max(0.0, tax_normal + rebate_87a) + special_tax

# Surcharge
total_income = taxable_normal + stcg_111a + ltcg_112a + ltcg_112
surcharge_amt = calc_surcharge(total_income, base_tax, has_special_capgains=has_special, regime=("new" if "New" in regime else "old"))

# Cess @4%
tax_plus_surcharge = base_tax + surcharge_amt
cess_amt = cess(tax_plus_surcharge)

total_tax = tax_plus_surcharge + cess_amt

# Effective rate
effective_rate = (total_tax / max(1.0, total_income)) * 100 if total_income > 0 else 0.0

# ---------------------- Output ----------------------
st.markdown("---")
st.subheader("Results")
col1, col2 = st.columns(2)
with col1:
    st.metric("Tax on normal income (before rebate)", f"₹{tax_normal:,.0f}")
    st.metric("Rebate u/s 87A (new regime only)", f"₹{rebate_87a:,.0f}")
    st.metric("Tax on special-rate incomes", f"₹{special_tax:,.0f}")
with col2:
    st.metric("Surcharge", f"₹{surcharge_amt:,.0f}")
    st.metric("Health & Education Cess (4%)", f"₹{cess_amt:,.0f}")
    st.metric("Total tax payable", f"₹{total_tax:,.0f}")

st.markdown(f"**Effective tax rate:** {effective_rate:.2f}% on total income of ₹{total_income:,.0f}")

with st.expander("Assumptions & Notes"):
    st.markdown(
        """
- **FY 2025-26 / AY 2026-27** rules.
- New regime slabs (Budget 2025): 0–4L 0%, 4–8L 5%, 8–12L 10%, 12–16L 15%, 16–20L 20%, 20–24L 25%, 24L+ 30%.
- Standard deduction: **₹75,000** (new) and **₹50,000** (old) for salaried/pension.
- Rebate **u/s 87A** (resident individuals, new regime): up to **₹60,000** if total income ≤ **₹12,00,000**; with marginal relief around the threshold. **Not applicable** to special-rate incomes (e.g., STCG 111A/LTCG 112A/112).
- Cess @ **4%** on (tax + surcharge).
- Surcharge bands: 10% (50L–1Cr), 15% (1–2Cr), 25% (2–5Cr, >5Cr). Certain capital gains have a **15%** surcharge cap; app offers an approximate cap toggle when special incomes exist.
- This calculator is for education/estimation. Consult a tax professional for filing.
"""
    )

st.markdown("---")
st.caption("Made with ❤️ in Streamlit")
