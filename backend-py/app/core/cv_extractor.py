from __future__ import annotations

import base64
import io
import json
import re
import secrets
import shutil
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import httpx
from pymysql.connections import Connection

from app.config import load_app_config
from app.core.audit import record_audit_log_strict
from app.core.auth import hash_user_password, is_valid_email, normalize_vn_phone
from app.db import execute_stmt, query_all, query_one, query_scalar, serialize_rows, transaction
from app.responses import ApiError, parse_strict_int

_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_W_P = f"{_W_NS}p"
_W_TBL = f"{_W_NS}tbl"
_W_TR = f"{_W_NS}tr"
_W_TC = f"{_W_NS}tc"
_W_T = f"{_W_NS}t"
_W_TAB = f"{_W_NS}tab"
_W_BR = f"{_W_NS}br"
_W_BODY = f"{_W_NS}body"

_EMAIL_FIND_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_FIND_RE = re.compile(r"(?:\+84|0)(?:[\s.\-]*\d){9,10}")
_URL_NOISE_RE = re.compile(r"(?:https?://|www\.|linkedin\.com|github\.com|facebook\.com)", re.I)

_NAME_LABELED_RE = re.compile(
    r"(?:Họ\s*(?:và\s*)?tên|Full\s*name|Name)\s*[:\-]\s*([^\n|:]{2,80})", re.I
)
_ADDRESS_LABELED_RE = re.compile(
    r"(?:Địa\s*chỉ|Address|Nơi\s*ở|Chỗ\s*ở)\s*[:\-]\s*([^\n|]{4,200})", re.I
)
_SPEC_LABELED_RE = re.compile(
    r"(?:Chuyên\s*môn|Vị\s*trí(?:\s*ứng\s*tuyển)?|Specialization|Position)\s*[:\-]\s*([^\n|]{3,100})",
    re.I,
)
_ADDRESS_MARKER_RE = re.compile(
    r"\b(?:Quận|Huyện|Phường|Thành\s*phố|TP\.?\s*[A-ZĐ]|Hà\s*Nội|Hồ\s*Chí\s*Minh|HCM|Đà\s*Nẵng|Đường|District|Ward)\b",
    re.I,
)
_BIO_HEADING_RE = re.compile(
    r"^\s*(?:Kinh\s*nghiệm(?:\s*giảng\s*dạy|\s*làm\s*việc)?|Giới\s*thiệu(?:\s*bản\s*thân)?|Tóm\s*tắt|Summary|Profile|Experience|Teaching\s*Experience)\s*[:\-]?\s*$",
    re.I,
)
_SECTION_STOP_RE = re.compile(
    r"^\s*(?:Học\s*vấn|Education|Chứng\s*chỉ|Certificates?|Certifications?|Kỹ\s*năng|Skills?|Liên\s*hệ|Contact|Hoạt\s*động|References?|Người\s*tham\s*chiếu|Mục\s*tiêu)\s*[:\-]?\s*$",
    re.I,
)
_YEARS_EXP_RE = re.compile(r"\b\d+\s*\+?\s*(?:năm|years?)\b", re.I)

_NAME_NOISE_KEYWORDS = (
    "curriculum vitae",
    "resume",
    "sơ yếu lý lịch",
    "hồ sơ",
    "ứng tuyển",
    "liên hệ",
    "contact",
    "thông tin cá nhân",
    "personal information",
    "profile",
    "giáo viên",
    "giảng viên",
    "teacher",
    "lecturer",
    "tutor",
    "ielts",
    "toeic",
    "hsk",
    "topik",
    "jlpt",
    "tesol",
    "celta",
    "kinh nghiệm",
    "experience",
    "học vấn",
    "education",
    "chứng chỉ",
    "certificate",
    "kỹ năng",
    "skills",
    "mục tiêu",
    "objective",
    "summary",
    "địa chỉ",
    "address",
    "email",
    "phone",
    "điện thoại",
)

_CERT_PATTERNS = (
    re.compile(r"\bIELTS\s*(?:Academic|General)?\s*[:\-]?\s*\d(?:\.\d)?", re.I),
    re.compile(r"\bTOEIC\s*(?:L&R|4\s*kỹ\s*năng)?\s*[:\-]?\s*\d{3}", re.I),
    re.compile(r"\bHSK\s*[1-6]\b(?:\s*[:\-]?\s*\d{3})?", re.I),
    re.compile(r"\bHSKK\s*(?:Sơ\s*cấp|Trung\s*cấp|Cao\s*cấp)?", re.I),
    re.compile(r"\bTOPIK\s*(?:II|I|[1-6])\b", re.I),
    re.compile(r"\bJLPT\s*N[1-5]\b", re.I),
    re.compile(r"\bNAT[\-\s]?TEST\s*[1-5]Q\b", re.I),
    re.compile(r"\b(?:TESOL|CELTA|DELTA|TEFL|TKT|CPE|CAE|FCE|C1|C2)\b", re.I),
    re.compile(
        r"\b(?:Thạc\s*sĩ|ThS\.?|Tiến\s*sĩ|TS\.?|Cử\s*nhân|Đại\s*học|Bachelor(?:\s+of\s+[A-Za-z ]+)?|Master(?:\s+of\s+[A-Za-z ]+)?)[^\n|;]{0,75}",
        re.I,
    ),
)

_ACADEMIC_PREFIX_RE = re.compile(r"^(?:ThS\.?|TS\.?|GV\.?|Mr\.?|Ms\.?|Mrs\.?|Dr\.?)\s+", re.I)

_TRACK_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("ielts", re.compile(r"\bielts\b", re.I), "Luyện thi IELTS"),
    ("toeic", re.compile(r"\btoeic\b", re.I), "Luyện thi TOEIC"),
    (
        "chinese",
        re.compile(r"tiếng\s*trung|\bhskk?\b|hán\s*ngữ|\bchinese\b|\bmandarin\b|ngôn\s*ngữ\s*trung", re.I),
        "Tiếng Trung (HSK)",
    ),
    (
        "korean",
        re.compile(r"tiếng\s*hàn|\btopik\b|hàn\s*quốc|\bkorean\b|ngôn\s*ngữ\s*hàn", re.I),
        "Tiếng Hàn (TOPIK)",
    ),
    (
        "japanese",
        re.compile(r"tiếng\s*nhật|\bjlpt\b|nat[\-\s]?test|nhật\s*ngữ|\bjapanese\b|ngôn\s*ngữ\s*nhật", re.I),
        "Tiếng Nhật (JLPT)",
    ),
    (
        "english_comm",
        re.compile(
            r"giao\s*tiếp|tiếng\s*anh|\benglish\b|ngôn\s*ngữ\s*anh|\btesol\b|\bcelta\b|\btefl\b",
            re.I,
        ),
        "Tiếng Anh Giao tiếp",
    ),
)


def _normalize_text(raw: str) -> str:
    text = unicodedata.normalize("NFC", raw or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(ch if ch in ("\n", "\t") or ord(ch) >= 32 else " " for ch in text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    compact_lines: list[str] = []
    prev_blank = False
    for ln in lines:
        if ln == "":
            if not prev_blank:
                compact_lines.append("")
            prev_blank = True
        else:
            compact_lines.append(ln)
            prev_blank = False
    return "\n".join(compact_lines).strip()


def _resolve_tesseract_cmd(configured: str) -> str | None:
    candidates = [
        configured.strip(),
        shutil.which("tesseract") or "",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for cand in candidates:
        if cand and Path(cand).is_file():
            return cand
    return None


def _try_tesseract_ocr(image_bytes: bytes, configured_cmd: str) -> str:
    exe = _resolve_tesseract_cmd(configured_cmd)
    if not exe:
        return ""
    suffix = ".png"
    if image_bytes.startswith(b"\xff\xd8\xff"):
        suffix = ".jpg"
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(image_bytes)
            tmp_path = Path(tmp.name)
        for lang in ("vie+eng", "eng"):
            proc = subprocess.run(
                [exe, str(tmp_path), "stdout", "-l", lang],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=20,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
        return ""
    except Exception:
        return ""
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _extract_docx_paragraph_text(elem: ET.Element) -> str:
    chunks: list[str] = []
    for node in elem.iter():
        if node.tag == _W_T and node.text:
            chunks.append(node.text)
        elif node.tag == _W_TAB:
            chunks.append(" ")
        elif node.tag == _W_BR:
            chunks.append("\n")
    return "".join(chunks).strip()


def _extract_docx_xml_lines(xml_bytes: bytes) -> list[str]:
    root = ET.fromstring(xml_bytes)
    body = root.find(_W_BODY)
    container = body if body is not None else root
    lines: list[str] = []
    for child in list(container):
        if child.tag == _W_P:
            txt = _extract_docx_paragraph_text(child)
            if txt:
                lines.append(txt)
        elif child.tag == _W_TBL:
            for tr in child.findall(_W_TR):
                cells: list[str] = []
                last_cell_norm = ""
                for tc in tr.findall(_W_TC):
                    p_texts = [
                        _extract_docx_paragraph_text(p)
                        for p in tc.findall(_W_P)
                    ]
                    cell_text = "\n".join(t for t in p_texts if t).strip()
                    cell_norm = re.sub(r"\s+", " ", cell_text)
                    if cell_text and cell_norm != last_cell_norm:
                        cells.append(cell_text)
                        last_cell_norm = cell_norm
                if not cells:
                    continue
                if any("\n" in c for c in cells):
                    for c in cells:
                        lines.extend(c.split("\n"))
                else:
                    lines.append(" | ".join(cells))
    return lines


def _extract_raw_content(
    cv_bytes: bytes, ext: str, tesseract_cmd: str
) -> tuple[str, list[bytes], list[str]]:
    warnings: list[str] = []
    multimodal_images: list[bytes] = []

    if ext == ".pdf":
        import pymupdf  # Lazy import so module stays lightweight until PDF parsing runs

        try:
            doc = pymupdf.open(stream=cv_bytes, filetype="pdf")
        except Exception as exc:
            raise ApiError("VALIDATION_ERROR", "Không thể đọc file PDF bị hỏng.", 400) from exc

        try:
            if doc.is_encrypted or doc.needs_pass:
                raise ApiError(
                    "VALIDATION_ERROR",
                    "File PDF bị đặt mật khẩu, không thể trích xuất.",
                    400,
                )
            total_pages = len(doc)
            max_pages = min(total_pages, 8)
            if total_pages > 8:
                warnings.append("CV dài hơn 8 trang; hệ thống chỉ phân tích 8 trang đầu.")

            page_texts: list[str] = []
            for idx in range(max_pages):
                page = doc[idx]
                page_width = float(page.rect.width or 600.0)
                blocks = [
                    b
                    for b in page.get_text("blocks")
                    if len(b) >= 7 and int(b[6]) == 0 and str(b[4] or "").strip()
                ]
                left_col = [b for b in blocks if float(b[2]) <= page_width * 0.42]
                right_col = [b for b in blocks if float(b[0]) >= page_width * 0.38]
                if len(left_col) >= 2 and len(right_col) >= 2:
                    ordered = sorted(left_col, key=lambda b: (float(b[1]), float(b[0]))) + sorted(
                        right_col, key=lambda b: (float(b[1]), float(b[0]))
                    )
                    used_ids = {id(b) for b in ordered}
                    remaining = [b for b in blocks if id(b) not in used_ids]
                    ordered.extend(sorted(remaining, key=lambda b: (float(b[1]), float(b[0]))))
                else:
                    ordered = sorted(blocks, key=lambda b: (round(float(b[1]) / 10.0), float(b[0])))
                page_texts.append("\n".join(str(b[4]).strip() for b in ordered))

            combined = "\n\n".join(t for t in page_texts if t.strip()).strip()
            non_ws_len = len(re.sub(r"\s+", "", combined))
            if non_ws_len < 40:
                ocr_texts: list[str] = []
                for idx in range(min(total_pages, 3)):
                    png_bytes = doc[idx].get_pixmap(dpi=180).tobytes("png")
                    multimodal_images.append(png_bytes)
                    ocr_out = _try_tesseract_ocr(png_bytes, tesseract_cmd)
                    if ocr_out:
                        ocr_texts.append(ocr_out)
                if ocr_texts:
                    combined = "\n\n".join(ocr_texts).strip()
            return combined, multimodal_images, warnings
        finally:
            doc.close()

    if ext == ".docx":
        lines: list[str] = []
        try:
            with zipfile.ZipFile(io.BytesIO(cv_bytes)) as zf:
                names = set(zf.namelist())
                for part_name in ("word/header1.xml", "word/document.xml", "word/footer1.xml"):
                    if part_name in names:
                        lines.extend(_extract_docx_xml_lines(zf.read(part_name)))
        except (zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
            raise ApiError("VALIDATION_ERROR", "File DOCX không hợp lệ hoặc bị hỏng.", 400) from exc
        return "\n".join(lines), multimodal_images, warnings

    if ext in {".png", ".jpg", ".jpeg"}:
        ocr_text = _try_tesseract_ocr(cv_bytes, tesseract_cmd)
        multimodal_images.append(cv_bytes)
        return ocr_text, multimodal_images, warnings

    return "", multimodal_images, warnings


def _detect_tracks(text: str) -> list[str]:
    found: list[str] = []
    for key, pattern, _label in _TRACK_RULES:
        if pattern.search(text):
            found.append(key)
    return found


def _match_courses_for_tracks(
    text: str, tracks: list[str], courses: list[dict[str, Any]]
) -> list[int]:
    matched_ids: list[int] = []
    seen: set[int] = set()
    lower_text = text.lower()
    has_exam_eng = "ielts" in tracks or "toeic" in tracks
    has_pedagogy = bool(re.search(r"\b(?:tesol|celta|tefl)\b|ngôn\s*ngữ\s*anh", text, re.I))

    for course in courses:
        cid = int(course["id"])
        code = str(course.get("courseCode") or "")
        group = str(course.get("languageGroup") or "")
        title = str(course.get("title") or "")
        hay = f"{code} {group} {title}".lower()

        is_match = False
        if code and re.search(rf"\b{re.escape(code.lower())}\b", lower_text):
            is_match = True
        if not is_match and "ielts" in tracks and "ielts" in hay:
            is_match = True
        if not is_match and "toeic" in tracks and "toeic" in hay:
            is_match = True
        if not is_match and "chinese" in tracks and any(k in hay for k in ("trung", "hsk", "chn")):
            is_match = True
        if (
            not is_match
            and "korean" in tracks
            and any(k in hay for k in ("hàn", "han", "topik", "kor"))
        ):
            is_match = True
        if (
            not is_match
            and "japanese" in tracks
            and any(k in hay for k in ("nhật", "nhat", "jlpt", "jpn"))
        ):
            is_match = True
        if (
            not is_match
            and "english_comm" in tracks
            and (not has_exam_eng or has_pedagogy)
            and any(k in hay for k in ("giao tiếp", "comm", "tiếng anh"))
            and "ielts" not in hay
            and "toeic" not in hay
        ):
            is_match = True

        if is_match and cid not in seen:
            seen.add(cid)
            matched_ids.append(cid)
    return matched_ids


def _looks_like_person_name(line: str) -> str | None:
    cleaned = line.strip(" |-•:")
    if len(cleaned) < 2 or len(cleaned) > 80:
        return None
    if "@" in cleaned or _URL_NOISE_RE.search(cleaned) or re.search(r"\d", cleaned):
        return None
    low = cleaned.lower()
    if any(kw in low for kw in _NAME_NOISE_KEYWORDS):
        return None
    without_prefix = _ACADEMIC_PREFIX_RE.sub("", cleaned).strip()
    words = [w for w in without_prefix.split() if re.fullmatch(r"[^\W\d_]+", w)]
    if not (2 <= len(words) <= 6) or len(words) != len(without_prefix.split()):
        return None
    if without_prefix == without_prefix.upper():
        prefix_match = _ACADEMIC_PREFIX_RE.match(cleaned)
        prefix = prefix_match.group(0) if prefix_match else ""
        return f"{prefix}{without_prefix.title()}"[:120]
    return cleaned[:120]


def _extract_qualifications(text: str) -> str:
    items: list[str] = []
    seen_low: set[str] = set()
    for pat in _CERT_PATTERNS:
        for match in pat.finditer(text):
            snippet = re.sub(r"\s+", " ", match.group(0)).strip(" ,;:-•")
            if len(snippet) < 2:
                continue
            key = snippet.lower()
            if key not in seen_low:
                seen_low.add(key)
                items.append(snippet)
    joined = ", ".join(items)
    return joined[:160]


def _extract_bio(lines: list[str]) -> str:
    for idx, ln in enumerate(lines):
        if _BIO_HEADING_RE.match(ln):
            collected: list[str] = []
            for nxt in lines[idx + 1 : idx + 6]:
                if not nxt:
                    if collected:
                        break
                    continue
                if _SECTION_STOP_RE.match(nxt):
                    break
                collected.append(nxt.lstrip("•-–* "))
                if len(collected) >= 4 or len(" ".join(collected)) >= 360:
                    break
            if collected:
                return re.sub(r"\s+", " ", " ".join(collected)).strip()[:500]
    exp_lines = [
        ln.lstrip("•-–* ")
        for ln in lines
        if _YEARS_EXP_RE.search(ln) and "@" not in ln and len(ln) >= 12
    ]
    if exp_lines:
        return re.sub(r"\s+", " ", " ".join(exp_lines[:3])).strip()[:500]
    return ""


def extract_local_regex_draft(
    raw_text: str, courses: list[dict[str, Any]]
) -> dict[str, Any]:
    norm_text = _normalize_text(raw_text)
    lines = [ln for ln in norm_text.split("\n") if ln.strip()]

    email = ""
    for match in _EMAIL_FIND_RE.finditer(norm_text):
        cand = match.group(0).strip().lower()
        if is_valid_email(cand):
            email = cand[:160]
            break

    phone = ""
    for match in _PHONE_FIND_RE.finditer(norm_text):
        cleaned = re.sub(r"[\s.\-]+", "", match.group(0))
        normalized = normalize_vn_phone(cleaned)
        if normalized:
            phone = normalized[:24]
            break

    full_name = ""
    labeled_name = _NAME_LABELED_RE.search(norm_text)
    if labeled_name:
        full_name = labeled_name.group(1).strip()[:120]
    else:
        for ln in lines[:15]:
            cand_name = _looks_like_person_name(ln)
            if cand_name:
                full_name = cand_name
                break

    address = ""
    labeled_addr = _ADDRESS_LABELED_RE.search(norm_text)
    if labeled_addr:
        address = labeled_addr.group(1).strip()[:255]
    else:
        for ln in lines:
            if "@" in ln or _URL_NOISE_RE.search(ln):
                continue
            if _ADDRESS_MARKER_RE.search(ln) and 6 <= len(ln) <= 200:
                address = ln.strip("•-–* ")[:255]
                break

    qualification = _extract_qualifications(norm_text)
    tracks = _detect_tracks(norm_text)
    suggested_course_ids = _match_courses_for_tracks(norm_text, tracks, courses)

    specialization = ""
    labeled_spec = _SPEC_LABELED_RE.search(norm_text)
    if labeled_spec:
        specialization = labeled_spec.group(1).strip()[:120]
    elif tracks:
        labels_by_key = {k: lbl for k, _pat, lbl in _TRACK_RULES}
        picked_labels = [labels_by_key[t] for t in tracks if t in labels_by_key]
        if "ielts" in tracks or "toeic" in tracks:
            picked_labels = [lbl for lbl in picked_labels if lbl != "Tiếng Anh Giao tiếp"]
        specialization = " / ".join(picked_labels[:2])[:120]

    bio = _extract_bio(lines)

    return {
        "fullName": full_name,
        "email": email,
        "phone": phone,
        "specialization": specialization,
        "qualification": qualification,
        "address": address,
        "bio": bio,
        "suggestedCourseIds": suggested_course_ids,
    }


def _try_gemini_extraction(
    *,
    norm_text: str,
    cv_bytes: bytes,
    ext: str,
    mime_type: str,
    multimodal_images: list[bytes],
    courses: list[dict[str, Any]],
    regex_hint: dict[str, Any],
    api_key: str,
    model: str,
    timeout_seconds: int,
) -> tuple[dict[str, Any] | None, str | None]:
    if not api_key:
        return None, None

    course_list_text = "\n".join(
        f"- id={c['id']}, code={c['courseCode']}, group={c['languageGroup']}, title={c['title']}"
        for c in courses
    )
    prompt = (
        "Bạn là bộ trích xuất hồ sơ giáo viên trung tâm ngoại ngữ. "
        "Chỉ trích xuất thông tin thực sự có trong CV, KHÔNG bịa dữ liệu. "
        "Trả về duy nhất 1 object JSON có đúng các khóa sau:\n"
        '{"fullName":"","email":"","phone":"","specialization":"","qualification":"","address":"","bio":"","suggestedCourseIds":[]}\n'
        "Quy tắc:\n"
        "- phone: chuẩn hóa số điện thoại Việt Nam (ví dụ 0912345678).\n"
        "- qualification: gom gọn bằng cấp/chứng chỉ nổi bật (tối đa 160 ký tự).\n"
        "- specialization: chuyên môn giảng dạy ngắn gọn (tối đa 120 ký tự).\n"
        "- bio: tóm tắt kinh nghiệm giảng dạy 1-3 câu tiếng Việt (tối đa 500 ký tự).\n"
        "- suggestedCourseIds: mảng các số nguyên id khóa học phù hợp TỪ DANH SÁCH SAU (không thêm id ngoài danh sách):\n"
        f"{course_list_text}\n"
        f"Gợi ý Regex cục bộ để tham chiếu (có thể sửa nếu sai): {json.dumps(regex_hint, ensure_ascii=False)}"
    )

    parts: list[dict[str, Any]]
    if len(norm_text) >= 80:
        parts = [{"text": f"{prompt}\n\nNội dung CV:\n{norm_text[:16000]}"}]
    elif ext == ".pdf":
        parts = [
            {
                "inline_data": {
                    "mime_type": "application/pdf",
                    "data": base64.b64encode(cv_bytes).decode("ascii"),
                }
            },
            {"text": prompt},
        ]
    elif multimodal_images:
        img_mime = mime_type if mime_type in {"image/png", "image/jpeg"} else "image/png"
        parts = [
            {
                "inline_data": {
                    "mime_type": img_mime,
                    "data": base64.b64encode(multimodal_images[0]).decode("ascii"),
                }
            },
            {"text": prompt},
        ]
    else:
        return None, None

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }

    try:
        with httpx.Client(timeout=float(max(5, timeout_seconds)), trust_env=True) as client:
            resp = client.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
            )
            if resp.status_code != 200:
                return (
                    None,
                    "Không thể gọi AI trích xuất (lỗi kết nối hoặc hạn mức) — đã tự động dùng bộ trích xuất cục bộ (Regex).",
                )
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise ValueError("empty candidates")
            text_out = (
                candidates[0].get("content", {}).get("parts", [{}])[0].get("text") or ""
            ).strip()
            parsed = json.loads(text_out)
            if not isinstance(parsed, dict):
                raise ValueError("non-object json")
            return parsed, None
    except Exception:
        return (
            None,
            "Không thể gọi AI trích xuất (lỗi kết nối hoặc hạn mức) — đã tự động dùng bộ trích xuất cục bộ (Regex).",
        )


def _list_courses_for_matching(conn: Connection) -> list[dict[str, Any]]:
    return serialize_rows(
        query_all(
            conn,
            """SELECT id, course_code AS courseCode, language_group AS languageGroup,
                      title, level_label AS levelLabel
               FROM courses
               ORDER BY course_code ASC, id ASC""",
        )
    )


def _parse_strict_course_ids(raw: Any) -> list[int]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ApiError("VALIDATION_ERROR", "Danh sách khóa học phải là mảng ID.", 400)
    out: list[int] = []
    seen: set[int] = set()
    for item in raw:
        parsed = parse_strict_int(item)
        if parsed is None or parsed <= 0:
            raise ApiError("VALIDATION_ERROR", "Mã khóa học không hợp lệ.", 400)
        if parsed not in seen:
            seen.add(parsed)
            out.append(parsed)
    return out


def extract_cv_hybrid(
    conn: Connection, cv_bytes: bytes, file_name: str, mime_type: str
) -> dict[str, Any]:
    cfg = load_app_config()
    cv_cfg = cfg.get("cv_ai") or {}
    gemini_api_key = str(cv_cfg.get("gemini_api_key") or "").strip()
    gemini_model = str(cv_cfg.get("gemini_model") or "gemini-2.5-flash").strip()
    timeout_seconds = int(cv_cfg.get("timeout_seconds") or 20)
    tesseract_cmd = str(cv_cfg.get("tesseract_cmd") or "").strip()

    ext = Path(file_name).suffix.lower()
    raw_text, multimodal_images, warnings = _extract_raw_content(cv_bytes, ext, tesseract_cmd)
    norm_text = _normalize_text(raw_text)
    courses = _list_courses_for_matching(conn)
    valid_course_ids = {int(c["id"]) for c in courses}

    local_draft = extract_local_regex_draft(norm_text, courses)
    ai_draft, ai_warning = _try_gemini_extraction(
        norm_text=norm_text,
        cv_bytes=cv_bytes,
        ext=ext,
        mime_type=mime_type,
        multimodal_images=multimodal_images,
        courses=courses,
        regex_hint=local_draft,
        api_key=gemini_api_key,
        model=gemini_model,
        timeout_seconds=timeout_seconds,
    )
    if ai_warning:
        warnings.append(ai_warning)

    extraction_mode = "hybrid_ai" if ai_draft is not None else "local_regex"

    def pick_str(key: str, max_len: int) -> str:
        ai_val = str(ai_draft.get(key) or "").strip() if ai_draft is not None else ""
        local_val = str(local_draft.get(key) or "").strip()
        return (ai_val or local_val)[:max_len]

    full_name = pick_str("fullName", 120)
    specialization = pick_str("specialization", 120)
    qualification = pick_str("qualification", 160)
    address = pick_str("address", 255)
    bio = pick_str("bio", 500)

    raw_email = pick_str("email", 160).lower()
    email = raw_email if is_valid_email(raw_email) else str(local_draft.get("email") or "")[:160]

    raw_phone = pick_str("phone", 32)
    norm_phone = normalize_vn_phone(re.sub(r"[\s.\-]+", "", raw_phone)) if raw_phone else None
    phone = norm_phone[:24] if norm_phone else str(local_draft.get("phone") or "")[:24]

    suggested_course_ids: list[int] = []
    if ai_draft is not None and isinstance(ai_draft.get("suggestedCourseIds"), list):
        for item in ai_draft["suggestedCourseIds"]:
            cid = parse_strict_int(item)
            if cid is not None and cid in valid_course_ids and cid not in suggested_course_ids:
                suggested_course_ids.append(cid)
    if not suggested_course_ids:
        suggested_course_ids = [
            cid for cid in local_draft.get("suggestedCourseIds", []) if cid in valid_course_ids
        ]

    draft = {
        "fullName": full_name,
        "email": email,
        "phone": phone,
        "specialization": specialization,
        "qualification": qualification,
        "address": address,
        "bio": bio,
        "suggestedCourseIds": suggested_course_ids,
    }

    matched_user: dict[str, Any] | None = None
    if email:
        u_row = query_one(
            conn,
            """SELECT u.id, u.email, u.full_name AS fullName, u.role,
                      u.account_status AS accountStatus,
                      t.id AS teacherId, t.teacher_code AS teacherCode
               FROM users u
               LEFT JOIN teachers t ON t.user_id = u.id
               WHERE LOWER(u.email) = LOWER(%s)
               LIMIT 1""",
            (email,),
        )
        if u_row is not None:
            matched_user = dict(u_row)

    matched_teacher: dict[str, Any] | None = None
    if email or phone:
        t_row = query_one(
            conn,
            """SELECT id, teacher_code AS teacherCode, full_name AS fullName,
                      email, phone, user_id AS userId
               FROM teachers
               WHERE (%s <> '' AND LOWER(email) = LOWER(%s))
                  OR (%s <> '' AND phone = %s)
               LIMIT 1""",
            (email, email, phone, phone),
        )
        if t_row is not None:
            matched_teacher = dict(t_row)
            warnings.append(
                f"Đã có hồ sơ giáo viên {t_row['teacherCode']} ({t_row['fullName']}) trùng email hoặc số điện thoại."
            )

    if len(re.sub(r"\s+", "", norm_text)) < 40 and ai_draft is None and ext in {".pdf", ".png", ".jpg", ".jpeg"}:
        warnings.append(
            "File CV là ảnh/PDF scan nhưng máy chủ chưa cấu hình GEMINI_API_KEY hoặc Tesseract OCR. "
            "Vui lòng nhập tay thông tin bên dưới hoặc tải bản PDF có lớp chữ / DOCX."
        )
    else:
        missing_labels: list[str] = []
        if not full_name:
            missing_labels.append("Họ tên")
        if not email:
            missing_labels.append("Email")
        if not phone:
            missing_labels.append("Số điện thoại")
        if not specialization:
            missing_labels.append("Chuyên môn")
        if not suggested_course_ids:
            missing_labels.append("Khóa học gợi ý")
        if missing_labels:
            warnings.append(f"Chưa trích xuất được: {', '.join(missing_labels)}. Vui lòng bổ sung.")

    return {
        "extractionMode": extraction_mode,
        "fileName": file_name,
        "fileSizeBytes": len(cv_bytes),
        "draft": draft,
        "matchedUser": matched_user,
        "matchedTeacher": matched_teacher,
        "warnings": warnings,
        "rawTextPreview": norm_text[:700],
    }


def _generate_unique_teacher_code(conn: Connection) -> str:
    for _ in range(10):
        code = "GV-" + secrets.token_hex(3).upper()[:5]
        exists = query_one(conn, "SELECT id FROM teachers WHERE teacher_code = %s LIMIT 1", (code,))
        if exists is None:
            return code
    return "GV-" + secrets.token_hex(4).upper()[:8]


def import_teacher_from_cv_draft(
    conn: Connection, admin_user: dict[str, Any], body: dict[str, Any]
) -> dict[str, Any]:
    account_mode = str(body.get("accountMode") or "").strip().lower()
    if account_mode not in {"link_existing", "create_new"}:
        raise ApiError(
            "VALIDATION_ERROR",
            "Chế độ tài khoản phải là 'link_existing' hoặc 'create_new'.",
            400,
        )

    full_name = str(body.get("fullName") or "").strip()[:120]
    if len(full_name) < 2:
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập họ và tên Giáo viên (tối thiểu 2 ký tự).", 400)

    raw_phone = str(body.get("phone") or "").strip()
    phone = normalize_vn_phone(re.sub(r"[\s.\-]+", "", raw_phone)) if raw_phone else None
    if not phone:
        raise ApiError("VALIDATION_ERROR", "Số điện thoại Việt Nam không hợp lệ.", 400)

    specialization = str(body.get("specialization") or "").strip()[:120]
    if len(specialization) < 2:
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập chuyên môn giảng dạy.", 400)

    qualification_raw = str(body.get("qualification") or "").strip()[:160]
    qualification = qualification_raw if qualification_raw else None
    address_raw = str(body.get("address") or "").strip()[:255]
    address = address_raw if address_raw else None
    bio_raw = str(body.get("bio") or "").strip()[:500]
    bio = bio_raw if bio_raw else None
    course_ids = _parse_strict_course_ids(body.get("courseIds"))

    with transaction(conn):
        if course_ids:
            found = int(
                query_scalar(
                    conn,
                    "SELECT COUNT(*) FROM courses WHERE id IN %s",
                    (tuple(course_ids),),
                )
                or 0
            )
            if found != len(course_ids):
                raise ApiError("COURSE_NOT_FOUND", "Có khóa học phân công không tồn tại.", 404)

        generated_password: str | None = None

        if account_mode == "link_existing":
            user_id = parse_strict_int(body.get("userId"))
            if user_id is None or user_id <= 0:
                raise ApiError("VALIDATION_ERROR", "Vui lòng chọn tài khoản muốn liên kết.", 400)
            if user_id == int(admin_user["id"]):
                raise ApiError(
                    "SELF_ROLE_CHANGE_FORBIDDEN",
                    "Không thể tự thay đổi phân quyền tài khoản Admin đang đăng nhập.",
                    403,
                )

            target_user = query_one(
                conn,
                """SELECT id, email, full_name, role, account_status
                   FROM users WHERE id = %s LIMIT 1 FOR UPDATE""",
                (user_id,),
            )
            if target_user is None:
                raise ApiError("NOT_FOUND", "Không tìm thấy tài khoản cần liên kết.", 404)
            if str(target_user["role"]) == "admin":
                raise ApiError(
                    "ADMIN_ACCOUNT_LOCKED",
                    "Không thể thay đổi vai trò tài khoản Admin duy nhất.",
                    403,
                )
            if str(target_user["account_status"]) == "pending_verification":
                raise ApiError(
                    "PENDING_VERIFICATION_LOCKED",
                    "Tài khoản đang chờ xác minh hồ sơ học viên.",
                    403,
                )

            body_email = str(body.get("email") or "").strip().lower()
            effective_email = (
                body_email
                if body_email and is_valid_email(body_email)
                else str(target_user["email"])
            )[:160]

            execute_stmt(
                conn,
                """UPDATE users
                   SET full_name = %s, phone = %s,
                       address = COALESCE(%s, address),
                       bio = COALESCE(%s, bio),
                       role = 'teacher', is_active = 1, account_status = 'active',
                       session_version = session_version + 1
                   WHERE id = %s""",
                (full_name, phone, address, bio, user_id),
            )

            existing_teacher = query_one(
                conn,
                "SELECT id, teacher_code FROM teachers WHERE user_id = %s LIMIT 1 FOR UPDATE",
                (user_id,),
            )
            if existing_teacher is not None:
                teacher_id = int(existing_teacher["id"])
                teacher_code = str(existing_teacher["teacher_code"])
                execute_stmt(
                    conn,
                    """UPDATE teachers
                       SET full_name = %s, phone = %s, email = %s,
                           specialization = %s, qualification = %s,
                           address = %s, bio = %s, is_active = 1
                       WHERE id = %s""",
                    (
                        full_name,
                        phone,
                        effective_email,
                        specialization,
                        qualification,
                        address,
                        bio,
                        teacher_id,
                    ),
                )
                execute_stmt(
                    conn,
                    "DELETE FROM teacher_qualifications WHERE teacher_id = %s",
                    (teacher_id,),
                )
            else:
                teacher_code = _generate_unique_teacher_code(conn)
                teacher_id, _ = execute_stmt(
                    conn,
                    """INSERT INTO teachers
                       (user_id, teacher_code, full_name, phone, email, specialization,
                        qualification, address, bio, is_active)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 1)""",
                    (
                        user_id,
                        teacher_code,
                        full_name,
                        phone,
                        effective_email,
                        specialization,
                        qualification,
                        address,
                        bio,
                    ),
                )
            response_email = str(target_user["email"])
        else:
            email = str(body.get("email") or "").strip().lower()[:160]
            if not is_valid_email(email):
                raise ApiError("VALIDATION_ERROR", "Email đăng nhập không hợp lệ.", 400)
            dup = query_one(
                conn,
                "SELECT id FROM users WHERE LOWER(email) = LOWER(%s) LIMIT 1 FOR UPDATE",
                (email,),
            )
            if dup is not None:
                raise ApiError(
                    "EMAIL_ALREADY_EXISTS",
                    "Email này đã có tài khoản trên hệ thống. Vui lòng chọn chế độ 'Gắn vào tài khoản đã có'.",
                    409,
                )

            raw_pw = str(body.get("initialPassword") or "").strip()
            if raw_pw == "":
                generated_password = f"Gv@{secrets.token_hex(3).upper()}!"
                raw_pw = generated_password
            else:
                if (
                    len(raw_pw) < 8
                    or len(raw_pw) > 128
                    or not re.search(r"[A-Z]", raw_pw)
                    or not re.search(r"[^A-Za-z0-9]", raw_pw)
                ):
                    raise ApiError(
                        "VALIDATION_ERROR",
                        "Mật khẩu khởi tạo phải dài 8–128 ký tự, gồm ít nhất 1 chữ in hoa và 1 ký tự đặc biệt.",
                        400,
                    )

            pw_hash = hash_user_password(raw_pw)
            user_id, _ = execute_stmt(
                conn,
                """INSERT INTO users
                   (email, password_hash, full_name, phone, address, bio, role, is_active, account_status, session_version)
                   VALUES (%s, %s, %s, %s, %s, %s, 'teacher', 1, 'active', 1)""",
                (email, pw_hash, full_name, phone, address, bio),
            )
            teacher_code = _generate_unique_teacher_code(conn)
            teacher_id, _ = execute_stmt(
                conn,
                """INSERT INTO teachers
                   (user_id, teacher_code, full_name, phone, email, specialization,
                    qualification, address, bio, is_active)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 1)""",
                (
                    user_id,
                    teacher_code,
                    full_name,
                    phone,
                    email,
                    specialization,
                    qualification,
                    address,
                    bio,
                ),
            )
            response_email = email

        for cid in course_ids:
            execute_stmt(
                conn,
                "INSERT IGNORE INTO teacher_qualifications (teacher_id, course_id) VALUES (%s, %s)",
                (teacher_id, cid),
            )

        execute_stmt(
            conn,
            """UPDATE job_applications
               SET status = 'approved', reviewed_by_user_id = %s, reviewed_at = NOW(),
                   created_teacher_id = %s,
                   decision_reason = 'Đã thiết lập qua công cụ Import CV Giáo viên'
               WHERE user_id = %s AND target_role = 'teacher' AND status = 'pending'""",
            (admin_user["id"], teacher_id, user_id),
        )
        record_audit_log_strict(
            conn,
            admin_user,
            "ADMIN_IMPORT_TEACHER_CV",
            "teachers",
            teacher_id,
            f"Thiết lập hồ sơ GV {teacher_code} từ CV (mode={account_mode}, user=#{user_id}, courses={len(course_ids)})",
        )

    return {
        "teacherId": teacher_id,
        "teacherCode": teacher_code,
        "userId": user_id,
        "email": response_email,
        "accountMode": account_mode,
        "courseIds": course_ids,
        "generatedPassword": generated_password,
    }
