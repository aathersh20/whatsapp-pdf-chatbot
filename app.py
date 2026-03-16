from flask import Flask, request, jsonify, render_template_string
import boto3, fitz, base64
from groq import Groq

app = Flask(__name__)
client = Groq(api_key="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")

HTML = """
<!DOCTYPE html>
<html>
<head>
<title>DocChat AI</title>
<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: Arial; background: #0d1117; color: #eee; display: flex; flex-direction: column; height: 100vh; }
.header { padding: 15px 25px; background: #161b22; border-bottom: 1px solid #30363d; display: flex; align-items: center; gap: 10px; }
.header h1 { color: #a371f7; font-size: 22px; }
.header span { color: #8b949e; font-size: 14px; }
.main { display: flex; flex: 1; overflow: hidden; }
.sidebar { width: 280px; background: #161b22; border-right: 1px solid #30363d; padding: 20px; display: flex; flex-direction: column; gap: 15px; overflow-y: auto; }
.upload-box { border: 2px dashed #a371f7; border-radius: 12px; padding: 25px; text-align: center; cursor: pointer; background: #1c2128; transition: 0.3s; }
.upload-box:hover { background: #2d1f3d; }
.upload-box .icon { font-size: 36px; margin-bottom: 8px; }
.upload-box h3 { color: #eee; margin-bottom: 4px; font-size: 15px; }
.upload-box p { color: #8b949e; font-size: 11px; }
.status { background: #1c2128; border-radius: 8px; padding: 10px; font-size: 12px; color: #3fb950; border: 1px solid #238636; text-align: center; display: none; }
.files-list { display: flex; flex-direction: column; gap: 8px; }
.file-item { background: #1c2128; border: 1px solid #30363d; border-radius: 8px; padding: 8px 12px; font-size: 12px; color: #8b949e; display: flex; align-items: center; gap: 6px; }
.file-item span { color: #3fb950; }
.chat-area { flex: 1; display: flex; flex-direction: column; }
#chat { flex: 1; overflow-y: auto; padding: 25px; display: flex; flex-direction: column; gap: 15px; }
.bot-msg { background: #1c2128; padding: 15px 20px; border-radius: 12px; max-width: 75%; align-self: flex-start; line-height: 1.6; border: 1px solid #30363d; white-space: pre-wrap; }
.user-msg { background: #a371f7; padding: 12px 18px; border-radius: 12px; max-width: 55%; align-self: flex-end; }
.input-area { padding: 15px 25px; background: #161b22; border-top: 1px solid #30363d; display: flex; gap: 10px; }
#question { flex: 1; padding: 12px 18px; border-radius: 25px; border: 1px solid #30363d; background: #1c2128; color: #eee; font-size: 15px; outline: none; }
#question:focus { border-color: #a371f7; }
#send-btn { background: #a371f7; color: #fff; border: none; padding: 12px 25px; border-radius: 25px; cursor: pointer; font-weight: bold; font-size: 15px; }
#send-btn:hover { background: #8957e5; }
.files-header { color: #8b949e; font-size: 12px; font-weight: bold; text-transform: uppercase; letter-spacing: 1px; }
</style>
</head>
<body>
<div class="header">
  <span>🤖</span>
  <h1>DocChat AI</h1>
  <span>Upload documents and ask anything</span>
</div>
<div class="main">
  <div class="sidebar">
    <div class="upload-box" onclick="document.getElementById('file').click()">
      <input type="file" id="file" accept=".pdf,.png,.jpg,.jpeg,.txt" style="display:none" onchange="uploadFile()">
      <div class="icon" id="upload-icon">📄</div>
      <h3>Upload Document</h3>
      <p>PDF · PNG · JPG · TXT</p>
    </div>
    <div class="status" id="status"></div>
    <div class="files-header">Uploaded Files</div>
    <div class="files-list" id="files-list"></div>
  </div>
  <div class="chat-area">
    <div id="chat">
      <div class="bot-msg">👋 Upload one or more documents and ask me anything! I remember all files until you refresh.</div>
    </div>
    <div class="input-area">
      <input type="text" id="question" placeholder="Ask anything about your documents..." onkeypress="if(event.key==='Enter')ask()">
      <button id="send-btn" onclick="ask()">Send →</button>
    </div>
  </div>
</div>
<script>
let uploadedFiles = {};
async function uploadFile() {
  const file = document.getElementById("file").files[0];
  if (!file) return;
  const status = document.getElementById("status");
  const icon = document.getElementById("upload-icon");
  status.style.display = "block";
  status.innerText = "⏳ Processing " + file.name + "...";
  icon.innerText = "⏳";
  const fd = new FormData();
  fd.append("file", file);
  try {
    const res = await fetch("/upload", {method:"POST", body:fd});
    const data = await res.json();
    if (data.error) { status.innerText = "❌ " + data.error; icon.innerText = "❌"; return; }
    uploadedFiles[file.name] = data.content;
    const words = data.content.split(" ").length;
    status.innerText = "✅ " + file.name + " ready!";
    icon.innerText = "📄";
    addFileToList(file.name, words);
    addMessage("bot", "✅ " + file.name + " loaded (~" + words + " words). Ask me anything!");
  } catch(e) {
    status.innerText = "❌ Upload failed!";
    icon.innerText = "❌";
  }
}
function addFileToList(name, words) {
  const list = document.getElementById("files-list");
  const div = document.createElement("div");
  div.className = "file-item";
  div.innerHTML = "<span>✅</span> " + name + " <small>(" + words + " words)</small>";
  list.appendChild(div);
}
async function ask() {
  const q = document.getElementById("question").value.trim();
  if (!q) return;
  if (Object.keys(uploadedFiles).length === 0) { addMessage("bot", "Please upload a file first!"); return; }
  addMessage("user", q);
  document.getElementById("question").value = "";
  try {
    const res = await fetch("/ask", {method:"POST", headers:{"Content-Type":"application/json"},
      body: JSON.stringify({question: q, files: uploadedFiles})});
    const data = await res.json();
    addMessage("bot", data.answer);
  } catch(e) {
    addMessage("bot", "Error getting response. Try again.");
  }
}
function addMessage(type, text) {
  const chat = document.getElementById("chat");
  const div = document.createElement("div");
  div.className = type === "user" ? "user-msg" : "bot-msg";
  div.innerText = text;
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
}
</script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML)

def ocr_image_with_groq(img_bytes):
    """Use Groq vision model to extract text from image"""
    b64 = base64.b64encode(img_bytes).decode("utf-8")
    response = client.chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        max_tokens=4096,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{b64}"}
                },
                {
                    "type": "text",
                    "text": "Extract ALL text from this image exactly as it appears. Include every word, number, and symbol. Do not summarize or skip anything."
                }
            ]
        }]
    )
    return response.choices[0].message.content

@app.route("/upload", methods=["POST"])
def upload():
    try:
        file = request.files["file"]
        filename = file.filename.lower()
        content = ""

        if filename.endswith(".txt"):
            content = file.read().decode("utf-8")

        elif filename.endswith((".png", ".jpg", ".jpeg")):
            content = ocr_image_with_groq(file.read())

        elif filename.endswith(".pdf"):
            pdf_bytes = file.read()
            pdf = fitz.open(stream=pdf_bytes, filetype="pdf")
            for page_num, page in enumerate(pdf):
                page_text = page.get_text().strip()
                if len(page_text) > 20:
                    content += f"\n[Page {page_num+1}]\n{page_text}\n"
                else:
                    # Image-based page - use Groq Vision OCR
                    pix = page.get_pixmap(dpi=150)
                    img_bytes = pix.tobytes("png")
                    ocr_text = ocr_image_with_groq(img_bytes)
                    content += f"\n[Page {page_num+1} - OCR]\n{ocr_text}\n"
        else:
            return jsonify({"error": "Unsupported file type"})

        return jsonify({"content": content.strip()})
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route("/ask", methods=["POST"])
def ask():
    try:
        data = request.json
        files = data.get("files", {})
        question = data.get("question", "")

        context = ""
        for fname, fcontent in files.items():
            context += f"\n\n=== FILE: {fname} ===\n{fcontent[:8000]}"

        prompt = f"""You are a highly accurate document assistant. You have access to these documents:
{context}

Instructions:
- Answer ONLY based on the document content above
- Be precise and detailed
- If answer spans multiple files, mention which file
- If you cannot find the answer, say so clearly

Question: {question}"""

        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )
        return jsonify({"answer": response.choices[0].message.content})
    except Exception as e:
        return jsonify({"answer": "Error: " + str(e)})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
