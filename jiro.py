from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import pandas as pd
import streamlit as st

UNIT_CONVERSIONS: Dict[str, Dict[str, Tuple[str, float]]] = {
    "Berat": {
        "gram (g)": ("g", 1.0),
        "kilogram (kg)": ("g", 1000.0),
        "miligram (mg)": ("g", 0.001),
        "ons (100g)": ("g", 100.0),
    },
    "Volume": {
        "mililiter (ml)": ("ml", 1.0),
        "liter (L)": ("ml", 1000.0),
    },
    "Kuantitas / Lembar": {
        "pcs / lembar / kapsul": ("pcs", 1.0),
        "lusin (12 pcs)": ("pcs", 12.0),
        "kodi (20 pcs)": ("pcs", 20.0),
        "rim (500 lembar)": ("pcs", 500.0),
    },
}

# Faktor pengali untuk tampilan harga per satuan standar (misal: per 100g / 100ml / 1 pcs)
DISPLAY_MULTIPLIER: Dict[str, Tuple[str, float]] = {
    "g": ("100 gram", 100.0),
    "ml": ("100 ml", 100.0),
    "pcs": ("1 pcs", 1.0),
}


@dataclass(frozen=True)
class ProductItem:
    name: str
    price: float
    amount: float
    unit_label: str
    pack_count: int = 1


@dataclass(frozen=True)
class EvaluatedProduct:
    name: str
    price: float
    total_base_amount: float
    base_unit: str
    unit_price: float
    display_unit_price: float
    display_unit_label: str
    diff_percent: float
    is_best: bool


def evaluate_products(
    items: List[ProductItem], category: str
) -> Tuple[List[EvaluatedProduct], Optional[str]]:
    """
    Menghitung harga per satuan dasar, mengurutkan dari yang paling murah,
    dan menghitung persentase selisih terhadap produk paling hemat.
    """
    if category not in UNIT_CONVERSIONS:
        return [], f"Kategori '{category}' tidak valid."

    if not items:
        return [], "Daftar barang kosong."

    unit_map = UNIT_CONVERSIONS[category]
    raw_results = []

    for item in items:
        if item.price <= 0:
            return [], f"Harga untuk '{item.name}' harus lebih besar dari 0."
        if item.amount <= 0 or item.pack_count <= 0:
            return [], f"Berat/volume dan jumlah kemasan untuk '{item.name}' harus lebih dari 0."
        if item.unit_label not in unit_map:
            return [], f"Satuan '{item.unit_label}' tidak cocok untuk kategori '{category}'."

        base_unit, factor = unit_map[item.unit_label]
        total_base_amount = item.amount * item.pack_count * factor
        unit_price = item.price / total_base_amount

        display_label, display_mult = DISPLAY_MULTIPLIER[base_unit]
        display_unit_price = unit_price * display_mult

        raw_results.append(
            {
                "name": item.name,
                "price": item.price,
                "total_base_amount": total_base_amount,
                "base_unit": base_unit,
                "unit_price": unit_price,
                "display_unit_price": display_unit_price,
                "display_unit_label": display_label,
            }
        )

    # Urutkan berdasarkan harga per satuan terkecil (termurah)
    raw_results.sort(key=lambda x: x["unit_price"])
    min_unit_price = raw_results[0]["unit_price"]

    evaluated: List[EvaluatedProduct] = []
    for res in raw_results:
        diff_percent = ((res["unit_price"] - min_unit_price) / min_unit_price) * 100.0
        # Toleransi floating point untuk item dengan harga satuan identik
        is_best = abs(res["unit_price"] - min_unit_price) < 1e-9

        evaluated.append(
            EvaluatedProduct(
                name=res["name"],
                price=res["price"],
                total_base_amount=res["total_base_amount"],
                base_unit=res["base_unit"],
                unit_price=res["unit_price"],
                display_unit_price=res["display_unit_price"],
                display_unit_label=res["display_unit_label"],
                diff_percent=diff_percent,
                is_best=is_best,
            )
        )

    return evaluated, None


def format_rupiah(value: float) -> str:
    return f"Rp {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def main() -> None:
    st.set_page_config(page_title="Kalkulator Cek Paling Hemat", page_icon="🛒", layout="centered")

    st.title("🛒 Kalkulator Perbandingan Harga Barang")
    st.caption("Bandingkan harga berdasarkan berat, volume, atau isi bersih untuk menemukan opsi paling hemat.")

    # Pengaturan Kategori & Jumlah Item
    col_cat, col_num = st.columns([2, 1])
    with col_cat:
        category = st.selectbox("Pilih Kategori Satuan", options=list(UNIT_CONVERSIONS.keys()))
    with col_num:
        num_items = st.number_input("Jumlah Barang", min_value=2, max_value=10, value=2, step=1)

    available_units = list(UNIT_CONVERSIONS[category].keys())
    items_input: List[ProductItem] = []

    st.divider()

    # Form Input Dinamis untuk tiap Barang
    for i in range(int(num_items)):
        with st.container(border=True):
            st.subheader(f"Barang #{i + 1}")
            c1, c2 = st.columns([2, 2])
            with c1:
                name = st.text_input(
                    "Nama / Varian Produk",
                    value=f"Produk {chr(65 + i)}",
                    key=f"name_{i}",
                )
            with c2:
                price = st.number_input(
                    "Harga Total (Rp)",
                    min_value=0.0,
                    value=10000.0 * (i + 1),
                    step=500.0,
                    key=f"price_{i}",
                )

            c3, c4, c5 = st.columns([2, 2, 1])
            with c3:
                amount = st.number_input(
                    "Isi / Berat per Kemasan",
                    min_value=0.01,
                    value=250.0 * (i + 1),
                    step=10.0,
                    key=f"amount_{i}",
                )
            with c4:
                unit_label = st.selectbox(
                    "Satuan",
                    options=available_units,
                    key=f"unit_{i}",
                )
            with c5:
                pack_count = st.number_input(
                    "Qty / Pack",
                    min_value=1,
                    value=1,
                    step=1,
                    help="Ubah jika membeli paket bundling (misal: isi 3 pcs)",
                    key=f"pack_{i}",
                )

            items_input.append(
                ProductItem(
                    name=name.strip() or f"Produk {chr(65 + i)}",
                    price=float(price),
                    amount=float(amount),
                    unit_label=unit_label,
                    pack_count=int(pack_count),
                )
            )

    # Eksekusi Perhitungan
    results, error_msg = evaluate_products(items_input, category)

    st.divider()
    st.subheader("📊 Hasil Perbandingan")

    if error_msg:
        st.error(error_msg)
        return

    # Highlight Pemenang
    best_items = [r for r in results if r.is_best]
    if len(best_items) == 1:
        winner = best_items[0]
        st.success(
            f"**Paling Hemat:** **{winner.name}** — "
            f"**{format_rupiah(winner.display_unit_price)}** per {winner.display_unit_label}"
        )
    else:
        names = ", ".join(w.name for w in best_items)
        st.info(
            f"**Seri (Sama Hematnya):** **{names}** — "
            f"**{format_rupiah(best_items[0].display_unit_price)}** per {best_items[0].display_unit_label}"
        )

    # Tabel Ringkasan
    table_data = []
    for idx, r in enumerate(results, start=1):
        status = "✅ Paling Hemat" if r.is_best else f"+{r.diff_percent:.1f}% lebih mahal"
        table_data.append(
            {
                "Peringkat": idx,
                "Produk": r.name,
                "Harga Beli": format_rupiah(r.price),
                "Total Isi": f"{r.total_base_amount:g} {r.base_unit}",
                f"Harga / {r.display_unit_label}": format_rupiah(r.display_unit_price),
                "Status": status,
            }
        )

    df = pd.DataFrame(table_data)
    st.dataframe(df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()