import streamlit as st
import torch
from PIL import Image
import torchvision.transforms as transforms
import json
import logging
import os
import socket
import time

from model import load_model


class LogstashHandler(logging.Handler):
    """Send newline-delimited JSON events to Logstash when configured."""
    def __init__(self, host, port):
        super().__init__()
        self.host, self.port = host, int(port)

    def emit(self, record):
        try:
            payload = json.dumps({"@timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                  "level": record.levelname, "logger": record.name,
                                  "message": record.getMessage(), "service": "versig"}) + "\n"
            with socket.create_connection((self.host, self.port), timeout=1) as conn:
                conn.sendall(payload.encode())
        except (OSError, ValueError):
            self.handleError(record)


logger = logging.getLogger("versig")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    logger.addHandler(logging.StreamHandler())
    if os.getenv("LOGSTASH_HOST"):
        logger.addHandler(LogstashHandler(os.getenv("LOGSTASH_HOST"), os.getenv("LOGSTASH_PORT", "5000")))

# --------------------------------------------------
# Page Configuration
# --------------------------------------------------

st.set_page_config(
    page_title="Signature Verification",
    page_icon="✍️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
  :root {
    --ink: #15253a;
    --muted: #68778b;
    --line: #e4eaf0;
    --paper: #ffffff;
    --wash: #f4f7fa;
    --teal: #087e83;
    --teal-dark: #08676d;
  }
  .stApp { background: #f4f7fa; color: var(--ink); }
  [data-testid="stHeader"] { background: transparent; }
  [data-testid="stMainBlockContainer"] { max-width: 1160px; padding-top: 2.2rem; padding-bottom: 3rem; }
  h1, h2, h3, p, label { color: var(--ink); }
  .brand-row { display:flex; align-items:center; gap:.75rem; margin-bottom:1.3rem; }
  .brand-mark { width:42px; height:42px; display:flex; align-items:center; justify-content:center;
    border-radius:14px; color:#fff; background:linear-gradient(145deg,#0a9290,#146e83); font-size:21px; }
  .brand-name { font-size:1.02rem; font-weight:750; letter-spacing:.01em; color:var(--ink); }
  .brand-caption { color:var(--muted); font-size:.78rem; margin-top:2px; }
  .hero { padding:1.6rem 1.8rem; border:1px solid var(--line); border-radius:22px;
    background:linear-gradient(115deg,#fff 35%,#edf8f7 100%); margin-bottom:1.35rem; }
  .eyebrow { color:var(--teal-dark); font-size:.72rem; font-weight:750; letter-spacing:.13em; text-transform:uppercase; }
  .hero h1 { font-size:clamp(1.75rem,3vw,2.45rem); line-height:1.12; margin:.55rem 0 .45rem; letter-spacing:-.035em; }
  .hero p { color:var(--muted); font-size:1rem; margin:0; max-width:660px; }
  .step-card { border:1px solid var(--line); background:var(--paper); border-radius:14px; padding:.85rem 1rem; }
  .step-number { color:var(--teal); font-size:.69rem; font-weight:800; letter-spacing:.12em; }
  .step-title { font-size:.91rem; font-weight:700; margin-top:.18rem; color:var(--ink); }
  .section-title { font-size:1.15rem; font-weight:750; margin:1.5rem 0 .2rem; }
  .section-note { color:var(--muted); font-size:.88rem; margin-bottom:.8rem; }
  [data-testid="stVerticalBlockBorderWrapper"] { background:var(--paper); border:1px solid var(--line); border-radius:18px; padding:.45rem .65rem; }
  .upload-label { display:flex; align-items:center; gap:.55rem; margin-bottom:.6rem; font-weight:750; color:var(--ink); }
  .upload-index { display:inline-flex; width:27px; height:27px; align-items:center; justify-content:center; border-radius:9px;
    background:#e8f5f4; color:var(--teal-dark); font-size:.75rem; }
  [data-testid="stFileUploader"] { border:1px dashed #cbd7df; border-radius:12px; padding:.55rem; background:#fbfcfd; }
  [data-testid="stFileUploader"] section { padding:.35rem; }
  [data-testid="stFileUploader"] button { border-radius:9px; }
  [data-testid="stImage"] img { border-radius:13px; border:1px solid var(--line); }
  .preview-label { color:var(--muted); font-size:.78rem; margin:.65rem 0 .35rem; }
  .stButton > button { min-height:3rem; border-radius:12px; font-weight:750; border:0;
    color:#fff; background:linear-gradient(100deg,#087e83,#126f86); box-shadow:0 6px 14px #087e8326; }
  .stButton > button:hover { color:#fff; border:0; background:linear-gradient(100deg,#066c71,#105f74); }
  .stButton > button:disabled { color:#82909b; background:#e4e9ed; box-shadow:none; }
  .result-card { border:1px solid var(--line); border-radius:18px; padding:1.35rem 1.5rem; background:#fff; }
  .result-card.match { border-left:5px solid #15957a; }
  .result-card.different { border-left:5px solid #d47a42; }
  .result-kicker { color:var(--muted); font-size:.72rem; letter-spacing:.12em; font-weight:750; text-transform:uppercase; }
  .result-title { color:var(--ink); font-size:1.5rem; font-weight:800; margin:.25rem 0 .35rem; }
  .result-copy { color:var(--muted); margin:0; font-size:.92rem; }
  .footer { border-top:1px solid var(--line); margin-top:2.5rem; padding-top:1rem; color:var(--muted); font-size:.78rem; }
  @media (max-width: 700px) {
    [data-testid="stMainBlockContainer"] { padding:1rem 1rem 2rem; }
    .hero { padding:1.2rem; }
  }
</style>

<div class="brand-row">
  <div class="brand-mark">✍</div>
  <div><div class="brand-name">VERSIG</div><div class="brand-caption">SIGNATURE AUTHENTICITY CHECK</div></div>
</div>
<section class="hero">
  <div class="eyebrow">Document security · Image analysis</div>
  <h1>Compare two signatures</h1>
  <p>Upload a reference and a signature to check whether they appear to belong to the same writer.</p>
</section>
""", unsafe_allow_html=True)

step_cols = st.columns(3)
for col, number, title in zip(step_cols, ("01", "02", "03"), ("Add images", "Review the pair", "See the result")):
    with col:
        st.markdown(f'<div class="step-card"><div class="step-number">STEP {number}</div><div class="step-title">{title}</div></div>', unsafe_allow_html=True)

# --------------------------------------------------
# Device
# --------------------------------------------------

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# --------------------------------------------------
# Load Model
# --------------------------------------------------

@st.cache_resource
def get_model():
    model = load_model("model/model.pth", device)
    return model

model = get_model()
logger.info("application_ready")

# --------------------------------------------------
# Image Transform
# --------------------------------------------------

transform = transforms.Compose([
    transforms.Grayscale(num_output_channels=1),
    transforms.Resize((155, 220)),
    transforms.ToTensor(),
    transforms.Normalize((0.5,), (0.5,))
])

# --------------------------------------------------
# Image Preprocessing
# --------------------------------------------------

def preprocess_image(image):

    image = image.convert("L")
    image = transform(image)
    image = image.unsqueeze(0)

    return image.to(device)

# --------------------------------------------------
# Prediction Function
# --------------------------------------------------

def verify_signatures(img1, img2):

    img1 = preprocess_image(img1)
    img2 = preprocess_image(img2)

    with torch.no_grad():

        logits = model(img1, img2)

        probability = torch.sigmoid(logits).item()

        prediction = probability > 0.5

    return prediction, probability

# --------------------------------------------------
# Upload Images
# --------------------------------------------------

st.markdown('<div class="section-title">Signature pair</div><div class="section-note">Use clear images of the signatures. PNG and JPG files are supported.</div>', unsafe_allow_html=True)
col1, col2 = st.columns(2)

with col1:
    with st.container(border=True):
        st.markdown('<div class="upload-label"><span class="upload-index">A</span> Reference signature</div>', unsafe_allow_html=True)
        uploaded_file1 = st.file_uploader("Choose reference image", type=["png", "jpg", "jpeg"], key="signature_a", label_visibility="collapsed")
        if uploaded_file1:
            image1 = Image.open(uploaded_file1)
            st.markdown('<div class="preview-label">REFERENCE PREVIEW</div>', unsafe_allow_html=True)
            st.image(image1, use_container_width=True)

with col2:
    with st.container(border=True):
        st.markdown('<div class="upload-label"><span class="upload-index">B</span> Signature to check</div>', unsafe_allow_html=True)
        uploaded_file2 = st.file_uploader("Choose comparison image", type=["png", "jpg", "jpeg"], key="signature_b", label_visibility="collapsed")
        if uploaded_file2:
            image2 = Image.open(uploaded_file2)
            st.markdown('<div class="preview-label">COMPARISON PREVIEW</div>', unsafe_allow_html=True)
            st.image(image2, use_container_width=True)

# --------------------------------------------------
# Compare and display result
# --------------------------------------------------

ready_to_compare = bool(uploaded_file1 and uploaded_file2)
_, button_col, _ = st.columns([1, 1.4, 1])
with button_col:
    compare_clicked = st.button("Compare signatures  →", use_container_width=True, disabled=not ready_to_compare)

if not ready_to_compare:
    st.caption("Add both images to enable the comparison.")

if compare_clicked:
    with st.spinner("Comparing signature patterns…"):
        prediction, probability = verify_signatures(image1, image2)
        logger.info("signature_verification_completed outcome=%s", "different" if prediction else "match")

    confidence = probability if prediction else 1 - probability
    result_type = "different" if prediction else "match"
    result_title = "Signatures differ" if prediction else "Likely a match"
    result_copy = "The model found differences between the two signature images." if prediction else "The model found similarities between the two signature images."

    st.markdown('<div class="section-title">Comparison result</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="result-card {result_type}"><div class="result-kicker">Model assessment</div><div class="result-title">{result_title}</div><p class="result-copy">{result_copy}</p></div>', unsafe_allow_html=True)
    metric_col, detail_col = st.columns([1, 2])
    with metric_col:
        st.metric("Confidence in shown result", f"{confidence * 100:.1f}%")
    with detail_col:
        st.markdown("**Model scores**")
        st.progress(float(confidence), text=f"Shown result · {confidence * 100:.1f}%")
        genuine_col, forged_col = st.columns(2)
        genuine_col.metric("Genuine score", f"{(1 - probability) * 100:.1f}%")
        forged_col.metric("Different score", f"{probability * 100:.1f}%")
    st.caption("This is an automated image comparison and should be reviewed alongside other evidence.")
# --------------------------------------------------
# Footer
# --------------------------------------------------

st.markdown('<div class="footer">VERSIG &nbsp;·&nbsp; Signature comparison powered by a Siamese neural network</div>', unsafe_allow_html=True)
