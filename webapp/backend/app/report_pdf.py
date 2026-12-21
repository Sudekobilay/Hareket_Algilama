from __future__ import annotations

import io
import sys
from pathlib import Path

import cv2
import numpy as np
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image, PageTemplate, Paragraph, Spacer, Table,
    TableStyle,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.frame_differencing import FrameDifferencer


def _font() -> tuple[str, str]:
    regular = Path("C:/Windows/Fonts/arial.ttf")
    bold = Path("C:/Windows/Fonts/arialbd.ttf")
    if regular.exists() and bold.exists():
        pdfmetrics.registerFont(TTFont("SudenazSans", str(regular)))
        pdfmetrics.registerFont(TTFont("SudenazSans-Bold", str(bold)))
        return "SudenazSans", "SudenazSans-Bold"
    return "Helvetica", "Helvetica-Bold"


def _read_rows(path: Path) -> list[dict[str, str]]:
    import csv
    if not path.is_file():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def _metrics(rows: list[dict[str, str]], method: str) -> list[dict[str, str]]:
    return [row for row in rows if row.get("algorithm") == method and row.get("sequence") != "MACRO_AVERAGE"]


def _image(image: np.ndarray, width_mm: float) -> Image:
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("PDF gorseli olusturulamadi.")
    stream = io.BytesIO(encoded.tobytes())
    return Image(stream, width=width_mm * mm, height=width_mm * mm * image.shape[0] / image.shape[1])


def _office_example(cdnet_root: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    sequence = cdnet_root / "office"
    inputs = sorted((sequence / "input").glob("in*.jpg"))
    gt_path = sequence / "groundtruth" / "gt001000.png"
    if not inputs or not gt_path.exists():
        raise FileNotFoundError("Office ornek kareleri bulunamadi.")
    fixed_detector = FrameDifferencer()
    otsu_detector = FrameDifferencer()
    target = 1000
    frame = None
    fixed_mask = None
    otsu_mask = None
    for path in inputs:
        index = int(path.stem[2:])
        if index > target:
            break
        frame = cv2.imread(str(path), cv2.IMREAD_COLOR)
        _, fixed_mask, _, _ = fixed_detector.process(
            frame, threshold=25, blur_kernel=21, min_area=600,
            threshold_method="Sabit Threshold",
        )
        _, otsu_mask, _, _ = otsu_detector.process(
            frame, threshold=25, blur_kernel=21, min_area=600,
            threshold_method="Otsu Threshold",
        )
    gt = cv2.imread(str(gt_path), cv2.IMREAD_GRAYSCALE)
    if frame is None or gt is None or fixed_mask is None or otsu_mask is None:
        raise ValueError("Office ornek gorselleri okunamadi.")
    return frame, gt, fixed_mask, otsu_mask


def build_report_pdf(
    project_root: Path,
    final_csv: Path,
    cdnet_root: Path,
    supplemental_csv: Path | None = None,
) -> bytes:
    regular, bold = _font()
    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "SudenazBody", parent=styles["BodyText"], fontName=regular,
        fontSize=9.2, leading=13, textColor=colors.HexColor("#334155"),
    )
    title_style = ParagraphStyle(
        "SudenazTitle", parent=styles["Title"], fontName=bold,
        fontSize=19, leading=23, alignment=TA_CENTER, textColor=colors.HexColor("#1e3a5f"),
    )
    heading_style = ParagraphStyle(
        "SudenazHeading", parent=styles["Heading2"], fontName=bold,
        fontSize=12, leading=15, textColor=colors.HexColor("#376daf"),
    )
    small = ParagraphStyle(
        "SudenazSmall", parent=body, fontSize=7.5, leading=10,
    )

    output = io.BytesIO()
    doc = BaseDocTemplate(
        output, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm,
        title="Hareket Algilayan Guvenlik Kamerasi",
    )
    column_width = 85 * mm
    column_gap = 8 * mm
    frame_height = 265 * mm
    left_frame = Frame(16 * mm, 16 * mm, column_width, frame_height, id="left")
    right_frame = Frame(
        16 * mm + column_width + column_gap, 16 * mm,
        column_width, frame_height, id="right",
    )

    def on_page(canvas, _doc) -> None:
        canvas.saveState()
        canvas.setFont(regular, 7)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(16 * mm, 8 * mm, "Hareket Algilayan Guvenlik Kamerasi | Sudenaz")
        canvas.drawRightString(194 * mm, 8 * mm, str(canvas.getPageNumber()))
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(
        id="ieee-two-column", frames=[left_frame, right_frame], onPage=on_page,
    )])
    story: list = [
        Paragraph("HAREKET ALGILAYAN GÜVENLİK KAMERASI", title_style),
        Spacer(1, 4 * mm),
        Paragraph("Frame Differencing ile gerçek zamanlı hareket algılama · Sudenaz", ParagraphStyle(
            "sub", parent=body, fontName=bold, fontSize=11, alignment=TA_CENTER,
        )),
        Spacer(1, 7 * mm),
        Paragraph("ÖZET", heading_style),
        Paragraph(
            "Bu rapor, sabit kameradan alınan ardışık karelerdeki değişimi "
            "Frame Differencing yöntemiyle algılayan bir güvenlik kamerası prototipini "
            "açıklamaktadır. Sistem; gri tona dönüştürme, Gaussian Blur, mutlak kare farkı, "
            "Sabit/Otsu eşikleme, morfoloji, kontur ve minimum alan filtresini kullanır.",
            body,
        ),
        Spacer(1, 5 * mm),
        Paragraph("I. GİRİŞ", heading_style),
        Paragraph(
            "Hareket algılama, güvenlik kameralarında sahnede değişen bölgeleri belirlemek "
            "için kullanılır. Ardışık kare farkı yaklaşımı, önceki kareyi referans alarak "
            "güncel karedeki değişimi doğrudan ölçer.",
            body,
        ),
        Paragraph("II. TEMEL KAVRAMLAR", heading_style),
        Paragraph(
            "Grayscale dönüşümü, Gaussian Blur, mutlak kare farkı, binary threshold, "
            "morfoloji ve kontur analizi görüntü işleme dersindeki temel işlemlerdir. "
            "Bu çalışma bu işlemleri ardışık karelere uygulayarak hareketli bölgeleri "
            "bulur; nesne tanıma veya takip yöntemi kullanmaz.",
            body,
        ),
        Paragraph("III. ÖNERİLEN YÖNTEM", heading_style),
        Paragraph(
            "BGR kare grayscale'e çevrilir ve Gaussian Blur uygulanır. Ardışık bulanık "
            "gri kareler cv2.absdiff ile karşılaştırılır. Sabit Threshold kullanıcı "
            "eşiklerini doğrudan uygular; Otsu Threshold fark görüntüsünün histogramından "
            "eşiği otomatik seçer. Sonrasında dilation, closing, dış kontur ve alan filtresi "
            "uygulanır.",
            body,
        ),
        Paragraph("IV. DENEYSEL DÜZENEK", heading_style),
        Paragraph(
            "CDnet2014/Sudenaz veri klasöründeki yedi final sekans kullanılır: office, "
            "winterStreet, streetCornerAtNight, fountain02, turnpike_0_5fps, backdoor ve highway. "
            "Kareler sayısal kimlikle eşleştirilir; temporalROI, ROI.bmp ve GT etiketi "
            "kuralları mevcut cdnet_evaluator.py içinde uygulanır.",
            body,
        ),
        Spacer(1, 4 * mm),
    ]

    rows = _read_rows(final_csv)
    if supplemental_csv is not None:
        rows.extend(_read_rows(supplemental_csv))
    fixed = _metrics(rows, "Sabit Threshold")
    otsu = _metrics(rows, "Otsu Threshold")
    table_data = [["Sekans", "Sabit F1", "Otsu F1"]]
    for row in fixed:
        otsu_row = next((r for r in otsu if r.get("sequence") == row.get("sequence")), None)
        table_data.append([
            row.get("sequence", ""),
            f"{float(row.get('f1') or 0):.4f}",
            f"{float(otsu_row.get('f1') or 0):.4f}" if otsu_row else "—",
        ])
    table = Table(table_data, colWidths=[42 * mm, 21 * mm, 21 * mm])
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), regular),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce9fa")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#334155")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
    ]))
    story.extend([
        Paragraph("V. DENEYSEL SONUÇLAR", heading_style),
        Paragraph(
            "Aşağıdaki tablo mevcut cdnet_final_results.csv dosyasındaki gerçek sekans "
            "sonuçlarını gösterir. Macro average satırları sekans sonuçlarıyla karıştırılmaz.",
            body,
        ),
        table,
        Spacer(1, 5 * mm),
    ])

    try:
        original, gt, fixed_prediction, otsu_prediction = _office_example(cdnet_root)
        story.extend([
            Paragraph("VI. GERÇEK ÖRNEK ÇIKTILAR", heading_style),
            Paragraph("Şekil 1. Office sekansından gerçek orijinal kare.", small),
            _image(original, 82),
            Spacer(1, 3 * mm),
            Paragraph("Şekil 2. Office sekansından gerçek ground truth.", small),
            _image(gt, 82),
            Spacer(1, 3 * mm),
            Paragraph("Şekil 3. Sabit Threshold tahmin maskesi.", small),
            _image(fixed_prediction, 82),
            Spacer(1, 3 * mm),
            Paragraph("Şekil 4. Otsu Threshold tahmin maskesi.", small),
            _image(otsu_prediction, 82),
        ])
    except Exception:
        story.append(Paragraph(
            "Gerçek örnek çıktı üretilemedi; rapor mevcut CSV sonuçlarıyla sınırlıdır.",
            body,
        ))

    story.extend([
        Spacer(1, 5 * mm),
        Paragraph("VII. TARTIŞMA VE SINIRLILIKLAR", heading_style),
        Paragraph(
            "İlk kare referans olarak tutulur. Kamera titremesi, ani ışık değişimi ve "
            "yavaş hareket yöntemin hata kaynağı olabilir. Gerçek kamera testi yapılmadıysa "
            "kamera başarısı iddia edilmez.",
            body,
        ),
        Spacer(1, 5 * mm),
        Paragraph("VIII. SONUÇ VE GELECEK ÇALIŞMALAR", heading_style),
        Paragraph(
            "Frame Differencing, açıklanabilir ve düşük maliyetli bir hareket algılama "
            "temeli sunar. Sabit/Otsu karşılaştırması, sahne koşullarına göre farklı "
            "davranışlar gösterir. Gelecek çalışmalarda daha geniş parametre taraması, "
            "gerçek kamera doğrulaması ve hata örneklerinin ayrıntılı incelenmesi gerekir.",
            body,
        ),
        Spacer(1, 5 * mm),
        Paragraph("KAYNAKLAR", heading_style),
        Paragraph("[1] Wang, Y. et al., “CDnet 2014: An Expanded Change Detection Benchmark Dataset,” 2014.", small),
        Paragraph("[2] Otsu, N., “A Threshold Selection Method from Gray-Level Histograms,” IEEE Transactions on Systems, Man, and Cybernetics, 1979.", small),
        Paragraph("[3] OpenCV, Image Thresholding, Smoothing Images, Contour Features and Morphological Transformations documentation.", small),
    ])
    doc.build(story)
    return output.getvalue()
