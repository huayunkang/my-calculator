"""Browser-only handwriting and formula image recognition component."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

import streamlit as st
import sympy as sp

from calculator_core import InputParseError, analyze_formula, parse_math_expr
from handwriting_core import HandwritingResult, convert_handwriting_result


MODEL_ID = "alephpi/FormulaNet"
MODEL_REVISION = "63e04c86fc96c2324811114351eeea8118bf6b28"

HANDWRITING_HTML = """
<section class="handwriting-root">
  <div class="mode-tabs" role="tablist" aria-label="手写公式输入方式">
    <button type="button" data-mode="drawing" class="active">手写画板</button>
    <button type="button" data-mode="upload">上传图片</button>
  </div>
  <div class="upload-panel" hidden>
    <label class="upload-label">
      <span>选择公式照片或截图</span>
      <input type="file" accept="image/png,image/jpeg,image/webp" />
    </label>
    <p>支持 PNG、JPG、WebP，最大 8 MB。图片只在当前浏览器处理。</p>
  </div>
  <div class="canvas-wrap">
    <canvas aria-label="手写公式画板"></canvas>
    <div class="empty-tip">在这里写一行公式，或切换到“上传图片”</div>
  </div>
  <div class="toolbar" aria-label="画板工具">
    <button type="button" data-action="pen" class="active">画笔</button>
    <button type="button" data-action="eraser">橡皮擦</button>
    <button type="button" data-action="undo">撤销一笔</button>
    <button type="button" data-action="crop">自动裁边</button>
    <button type="button" data-action="rotate-left">左转</button>
    <button type="button" data-action="rotate-right">右转</button>
    <button type="button" data-action="clear" class="danger">清空</button>
  </div>
  <button type="button" class="recognize">开始识别公式</button>
  <div class="progress" hidden>
    <div class="progress-track"><span></span></div>
    <div class="progress-label" aria-live="polite"></div>
  </div>
  <div class="status" aria-live="polite"></div>
  <label class="latex-result" hidden>
    <span>识别出的 LaTeX（可以先修改）</span>
    <textarea rows="2" spellcheck="false"></textarea>
  </label>
</section>
"""

HANDWRITING_CSS = """
.handwriting-root {
  --border: color-mix(in srgb, var(--st-text-color) 24%, transparent);
  --surface: var(--st-secondary-background-color);
  display: grid; gap: .75rem; width: 100%; color: var(--st-text-color);
}
.handwriting-root [hidden] { display: none !important; }
.mode-tabs { display: grid; grid-template-columns: 1fr 1fr; gap: .5rem; }
button, .upload-label {
  min-height: 44px; border: 1px solid var(--border); border-radius: .65rem;
  padding: .55rem .75rem; font: inherit; color: inherit; background: var(--surface);
  cursor: pointer; touch-action: manipulation;
}
button:hover, button:focus-visible, .upload-label:hover {
  border-color: var(--st-primary-color); outline: none;
}
button:focus-visible, .upload-label:focus-within {
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--st-primary-color) 35%, transparent);
}
button.active { color: white; background: var(--st-primary-color); border-color: var(--st-primary-color); }
button:disabled { cursor: wait; opacity: .6; }
.upload-panel {
  padding: .75rem; border: 1px dashed var(--border); border-radius: .75rem;
  background: color-mix(in srgb, var(--surface) 82%, transparent);
}
.upload-panel p { margin: .5rem 0 0; font-size: .85rem; opacity: .78; }
.upload-label { display: flex; align-items: center; justify-content: center; }
.upload-label input { position: absolute; width: 1px; height: 1px; opacity: 0; }
.canvas-wrap {
  position: relative; width: 100%; min-height: 230px; overflow: hidden;
  border: 2px solid var(--border); border-radius: .8rem; background: #fff;
}
canvas {
  display: block; width: 100%; height: 260px; background: #fff;
  cursor: crosshair; touch-action: none;
}
.empty-tip {
  position: absolute; inset: 0; display: grid; place-items: center;
  padding: 1rem; color: #667085; text-align: center; pointer-events: none;
}
.toolbar { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .5rem; }
.toolbar button { padding-inline: .35rem; }
.toolbar .danger { color: #b42318; }
.recognize {
  width: 100%; color: white; background: var(--st-primary-color);
  border-color: var(--st-primary-color); font-weight: 700;
}
.progress-track {
  height: 8px; overflow: hidden; border-radius: 999px;
  background: color-mix(in srgb, var(--st-text-color) 14%, transparent);
}
.progress-track span {
  display: block; width: 0; height: 100%; background: var(--st-primary-color);
  transition: width .2s ease-out;
}
.progress-label, .status { margin-top: .35rem; font-size: .88rem; line-height: 1.5; }
.status.error { color: #b42318; }
.status.success { color: #067647; }
.latex-result { display: grid; gap: .4rem; font-weight: 600; }
.latex-result textarea {
  box-sizing: border-box; width: 100%; min-height: 64px; resize: vertical;
  border: 1px solid var(--border); border-radius: .65rem; padding: .65rem;
  color: inherit; background: var(--surface); font: 500 .95rem/1.5 ui-monospace, monospace;
}
@media (max-width: 520px) {
  canvas { height: 220px; }
  .canvas-wrap { min-height: 200px; }
  .toolbar { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (prefers-reduced-motion: reduce) {
  .progress-track span { transition: none; }
}
"""

HANDWRITING_JS = f"""
const TRANSFORMERS_URL = "https://esm.sh/@huggingface/transformers@3.7.5?bundle";
const MODEL_ID = "{MODEL_ID}";
const MODEL_REVISION = "{MODEL_REVISION}";
const MEAN = 0.7931;
const STD = 0.1738;

function createModelWorker() {{
  const source = `
    const TRANSFORMERS_URL = ${{JSON.stringify(TRANSFORMERS_URL)}};
    let model;
    let tokenizer;
    let backend = "wasm";
    let lib;
    let modelId;
    let revision;
    const loadModel = async (device) => {{
      lib = lib || await import(TRANSFORMERS_URL);
      const {{ env, VisionEncoderDecoderModel, PreTrainedTokenizer }} = lib;
      env.allowLocalModels = false;
      if (env.backends?.onnx?.wasm) env.backends.onnx.wasm.proxy = true;
      backend = device;
      model = await VisionEncoderDecoderModel.from_pretrained(modelId, {{
        revision,
        dtype: "fp32",
        device,
        progress_callback: (info) => {{
          self.postMessage({{
            type: "progress",
            progress: Number(info.progress ?? 0),
            file: info.file ?? "",
            backend: device
          }});
        }}
      }});
      tokenizer = await PreTrainedTokenizer.from_pretrained(modelId, {{revision}});
    }};
    const runPrediction = async (buffer) => {{
      const one = new lib.Tensor("float32", new Float32Array(buffer), [1, 1, 384, 384]);
      const pixels = lib.cat([one, one, one], 1);
      const output = await model.generate({{inputs: pixels, max_new_tokens: 256}});
      return tokenizer.batch_decode(output, {{skip_special_tokens: true}})[0];
    }};
    self.onmessage = async (event) => {{
      const message = event.data;
      try {{
        if (message.type === "init") {{
          modelId = message.modelId;
          revision = message.revision;
          const preferred = message.preferWebGPU ? "webgpu" : "wasm";
          try {{
            await loadModel(preferred);
          }} catch (firstError) {{
            if (preferred !== "webgpu") throw firstError;
            self.postMessage({{type: "fallback", message: "WebGPU 不兼容，正在切换到通用模式。"}});
            await loadModel("wasm");
          }}
          self.postMessage({{type: "ready", backend}});
        }}
        if (message.type === "predict") {{
          if (!model || !tokenizer) throw new Error("模型尚未加载完成");
          let text;
          try {{
            text = await runPrediction(message.buffer);
          }} catch (predictionError) {{
            if (backend !== "webgpu") throw predictionError;
            self.postMessage({{
              type: "fallback",
              message: "当前公式模型不兼容 WebGPU，正在自动切换到通用模式。"
            }});
            await loadModel("wasm");
            text = await runPrediction(message.buffer);
          }}
          self.postMessage({{type: "result", latex: text, backend}});
        }}
      }} catch (error) {{
        self.postMessage({{type: "error", message: error?.message ?? String(error)}});
      }}
    }};
  `;
  const blob = new Blob([source], {{type: "text/javascript"}});
  return new Worker(URL.createObjectURL(blob), {{type: "module"}});
}}

function sharedRuntime() {{
  if (!globalThis.__calculatorHandwritingRuntime) {{
    globalThis.__calculatorHandwritingRuntime = {{
      worker: null,
      ready: false,
      loading: false,
      backend: "",
      listeners: new Set()
    }};
  }}
  return globalThis.__calculatorHandwritingRuntime;
}}

function notifyRuntime(message) {{
  const runtime = sharedRuntime();
  runtime.listeners.forEach((listener) => listener(message));
}}

function ensureWorker() {{
  const runtime = sharedRuntime();
  if (!runtime.worker) {{
    runtime.worker = createModelWorker();
    runtime.worker.onmessage = (event) => {{
      if (event.data.type === "ready") {{
        runtime.ready = true;
        runtime.loading = false;
        runtime.backend = event.data.backend;
      }}
      if (event.data.type === "error") runtime.loading = false;
      notifyRuntime(event.data);
    }};
  }}
  return runtime;
}}

function prepareTensor(sourceCanvas) {{
  const source = sourceCanvas.getContext("2d", {{willReadFrequently: true}});
  const width = sourceCanvas.width;
  const height = sourceCanvas.height;
  const pixels = source.getImageData(0, 0, width, height);
  let average = 0;
  for (let index = 0; index < pixels.data.length; index += 4) {{
    average += (pixels.data[index] + pixels.data[index + 1] + pixels.data[index + 2]) / 3;
  }}
  average /= width * height;
  const invert = average < 127;
  let minX = width, minY = height, maxX = -1, maxY = -1;
  for (let y = 0; y < height; y++) {{
    for (let x = 0; x < width; x++) {{
      const index = (y * width + x) * 4;
      let gray = (pixels.data[index] + pixels.data[index + 1] + pixels.data[index + 2]) / 3;
      if (invert) gray = 255 - gray;
      if (gray < 235) {{
        minX = Math.min(minX, x); minY = Math.min(minY, y);
        maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
      }}
    }}
  }}
  if (maxX < minX || maxY < minY) throw new Error("画板还是空的，请先写下公式。");
  const margin = Math.max(8, Math.round(Math.min(width, height) * .025));
  minX = Math.max(0, minX - margin); minY = Math.max(0, minY - margin);
  maxX = Math.min(width - 1, maxX + margin); maxY = Math.min(height - 1, maxY + margin);

  const croppedWidth = maxX - minX + 1;
  const croppedHeight = maxY - minY + 1;
  const temp = document.createElement("canvas");
  temp.width = 384; temp.height = 384;
  const ctx = temp.getContext("2d", {{willReadFrequently: true}});
  ctx.fillStyle = "#000"; ctx.fillRect(0, 0, 384, 384);
  const scale = Math.min(384 / croppedWidth, 384 / croppedHeight);
  const targetWidth = Math.max(1, Math.round(croppedWidth * scale));
  const targetHeight = Math.max(1, Math.round(croppedHeight * scale));
  const targetX = Math.floor((384 - targetWidth) / 2);
  const targetY = Math.floor((384 - targetHeight) / 2);

  const normalizedSource = document.createElement("canvas");
  normalizedSource.width = width; normalizedSource.height = height;
  const normalizedCtx = normalizedSource.getContext("2d");
  normalizedCtx.fillStyle = "#fff"; normalizedCtx.fillRect(0, 0, width, height);
  normalizedCtx.drawImage(sourceCanvas, 0, 0);
  if (invert) {{
    const data = normalizedCtx.getImageData(0, 0, width, height);
    for (let i = 0; i < data.data.length; i += 4) {{
      data.data[i] = 255 - data.data[i];
      data.data[i + 1] = 255 - data.data[i + 1];
      data.data[i + 2] = 255 - data.data[i + 2];
    }}
    normalizedCtx.putImageData(data, 0, 0);
  }}
  ctx.drawImage(
    normalizedSource, minX, minY, croppedWidth, croppedHeight,
    targetX, targetY, targetWidth, targetHeight
  );
  const output = ctx.getImageData(0, 0, 384, 384).data;
  const tensor = new Float32Array(384 * 384);
  for (let i = 0; i < tensor.length; i++) {{
    const gray = (output[i * 4] + output[i * 4 + 1] + output[i * 4 + 2]) / 3;
    tensor[i] = (gray / 255 - MEAN) / STD;
  }}
  return tensor;
}}

export default function(component) {{
  const {{parentElement, setStateValue, data}} = component;
  const root = parentElement.querySelector(".handwriting-root");
  const canvas = root.querySelector("canvas");
  const ctx = canvas.getContext("2d", {{willReadFrequently: true}});
  const tip = root.querySelector(".empty-tip");
  const fileInput = root.querySelector('input[type="file"]');
  const uploadPanel = root.querySelector(".upload-panel");
  const recognizeButton = root.querySelector(".recognize");
  const progress = root.querySelector(".progress");
  const progressBar = root.querySelector(".progress-track span");
  const progressLabel = root.querySelector(".progress-label");
  const status = root.querySelector(".status");
  const latexLabel = root.querySelector(".latex-result");
  const latexInput = latexLabel.querySelector("textarea");

  const state = root.__handwritingState ?? {{
    mode: "drawing", drawing: false, erasing: false, hasContent: false,
    history: [], source: "drawing", runtimeListener: null
  }};
  root.__handwritingState = state;

  const setStatus = (message, kind = "") => {{
    status.textContent = message;
    status.className = "status " + kind;
    setStateValue("status", kind || "idle");
    setStateValue("message", message);
  }};

  const fillWhite = () => {{
    ctx.save(); ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, canvas.width, canvas.height); ctx.restore();
  }};
  const saveHistory = () => {{
    state.history.push(canvas.toDataURL("image/png"));
    if (state.history.length > 20) state.history.shift();
  }};
  const loadUrl = (url) => new Promise((resolve, reject) => {{
    const image = new Image();
    image.onload = () => {{
      fillWhite();
      const ratio = Math.min(canvas.width / image.width, canvas.height / image.height);
      const width = image.width * ratio, height = image.height * ratio;
      ctx.drawImage(image, (canvas.width - width) / 2, (canvas.height - height) / 2, width, height);
      state.hasContent = true; tip.hidden = true; resolve();
    }};
    image.onerror = reject; image.src = url;
  }});
  const resizeCanvas = () => {{
    const previous = state.hasContent ? canvas.toDataURL("image/png") : null;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(320, Math.round(rect.width * ratio));
    const height = Math.round((rect.height || 260) * ratio);
    if (canvas.width === width && canvas.height === height) return;
    canvas.width = width; canvas.height = height; fillWhite();
    if (previous) loadUrl(previous);
  }};
  resizeCanvas();
  if (!state.resizeObserver) {{
    state.resizeObserver = new ResizeObserver(resizeCanvas);
    state.resizeObserver.observe(canvas);
  }}

  const pointerPosition = (event) => {{
    const rect = canvas.getBoundingClientRect();
    return {{
      x: (event.clientX - rect.left) * canvas.width / rect.width,
      y: (event.clientY - rect.top) * canvas.height / rect.height
    }};
  }};

  canvas.onpointerdown = (event) => {{
    event.preventDefault();
    saveHistory();
    state.drawing = true;
    canvas.setPointerCapture(event.pointerId);
    const point = pointerPosition(event);
    ctx.beginPath(); ctx.moveTo(point.x, point.y);
  }};
  canvas.onpointermove = (event) => {{
    if (!state.drawing) return;
    event.preventDefault();
    const point = pointerPosition(event);
    const scale = canvas.width / Math.max(canvas.clientWidth, 1);
    ctx.lineWidth = (state.erasing ? 24 : 4) * scale;
    ctx.lineCap = "round"; ctx.lineJoin = "round";
    ctx.strokeStyle = state.erasing ? "#fff" : "#111";
    ctx.lineTo(point.x, point.y); ctx.stroke();
    state.hasContent = true; tip.hidden = true;
  }};
  canvas.onpointerup = canvas.onpointercancel = () => {{ state.drawing = false; }};

  root.querySelectorAll(".mode-tabs button").forEach((button) => {{
    button.onclick = () => {{
      state.mode = button.dataset.mode;
      state.source = state.mode;
      root.querySelectorAll(".mode-tabs button").forEach((item) => item.classList.toggle("active", item === button));
      uploadPanel.hidden = state.mode !== "upload";
    }};
  }});

  fileInput.onchange = async () => {{
    const file = fileInput.files?.[0];
    if (!file) return;
    if (file.size > 8 * 1024 * 1024) {{
      setStatus("图片超过 8 MB，请裁剪或压缩后重试。", "error"); return;
    }}
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {{
      setStatus("仅支持 PNG、JPG 和 WebP 图片。", "error"); return;
    }}
    saveHistory();
    await loadUrl(URL.createObjectURL(file));
    state.source = "upload";
    setStatus("图片已载入，可先裁边或旋转，再开始识别。");
  }};

  const rotate = async (clockwise) => {{
    if (!state.hasContent) return;
    saveHistory();
    const snapshot = document.createElement("canvas");
    snapshot.width = canvas.width; snapshot.height = canvas.height;
    snapshot.getContext("2d").drawImage(canvas, 0, 0);
    const next = document.createElement("canvas");
    next.width = canvas.height; next.height = canvas.width;
    const nextCtx = next.getContext("2d");
    nextCtx.fillStyle = "#fff"; nextCtx.fillRect(0, 0, next.width, next.height);
    nextCtx.translate(next.width / 2, next.height / 2);
    nextCtx.rotate(clockwise ? Math.PI / 2 : -Math.PI / 2);
    nextCtx.drawImage(snapshot, -snapshot.width / 2, -snapshot.height / 2);
    await loadUrl(next.toDataURL("image/png"));
  }};

  const cropVisible = async () => {{
    if (!state.hasContent) return;
    const image = ctx.getImageData(0, 0, canvas.width, canvas.height);
    let minX = canvas.width, minY = canvas.height, maxX = -1, maxY = -1;
    for (let y = 0; y < canvas.height; y++) for (let x = 0; x < canvas.width; x++) {{
      const i = (y * canvas.width + x) * 4;
      const gray = (image.data[i] + image.data[i + 1] + image.data[i + 2]) / 3;
      if (gray < 235) {{ minX = Math.min(minX,x); minY = Math.min(minY,y); maxX = Math.max(maxX,x); maxY = Math.max(maxY,y); }}
    }}
    if (maxX < minX) return;
    saveHistory();
    const margin = Math.max(12, Math.round(Math.min(canvas.width, canvas.height) * .04));
    minX = Math.max(0,minX-margin); minY=Math.max(0,minY-margin);
    maxX=Math.min(canvas.width-1,maxX+margin); maxY=Math.min(canvas.height-1,maxY+margin);
    const temp = document.createElement("canvas");
    temp.width=maxX-minX+1; temp.height=maxY-minY+1;
    temp.getContext("2d").drawImage(canvas,minX,minY,temp.width,temp.height,0,0,temp.width,temp.height);
    await loadUrl(temp.toDataURL("image/png"));
  }};

  root.querySelectorAll(".toolbar button").forEach((button) => {{
    button.onclick = async () => {{
      const action = button.dataset.action;
      if (action === "pen" || action === "eraser") {{
        state.erasing = action === "eraser";
        root.querySelector('[data-action="pen"]').classList.toggle("active", !state.erasing);
        root.querySelector('[data-action="eraser"]').classList.toggle("active", state.erasing);
      }}
      if (action === "undo" && state.history.length) await loadUrl(state.history.pop());
      if (action === "crop") await cropVisible();
      if (action === "rotate-left") await rotate(false);
      if (action === "rotate-right") await rotate(true);
      if (action === "clear") {{
        saveHistory(); fillWhite(); state.hasContent = false; tip.hidden = false;
        latexLabel.hidden = true; latexInput.value = ""; setStateValue("latex", "");
        setStatus("");
      }}
    }};
  }});

  latexInput.oninput = () => {{
    setStateValue("latex", latexInput.value);
    setStateValue("source", state.source);
  }};

  if (data.latex && latexInput.value !== data.latex) {{
    latexInput.value = data.latex;
    latexLabel.hidden = false;
  }}

  if (!state.runtimeListener) {{
    state.runtimeListener = (message) => {{
      if (message.type === "progress") {{
        progress.hidden = false;
        const value = Math.max(0, Math.min(100, message.progress || 0));
        progressBar.style.width = value + "%";
        progressLabel.textContent = `正在下载识别模型 ${{Math.round(value)}}% ${{message.file ? "· " + message.file : ""}}`;
      }}
      if (message.type === "fallback") setStatus(message.message);
      if (message.type === "ready") {{
        progress.hidden = true;
        setStatus(`模型已加载（${{message.backend === "webgpu" ? "WebGPU 加速" : "通用兼容模式"}}），正在识别…`);
        const tensor = prepareTensor(canvas);
        sharedRuntime().worker.postMessage({{type: "predict", buffer: tensor.buffer}}, [tensor.buffer]);
      }}
      if (message.type === "result") {{
        recognizeButton.disabled = false;
        latexInput.value = message.latex || "";
        latexLabel.hidden = false;
        setStateValue("latex", latexInput.value);
        setStateValue("source", state.source);
        setStateValue("backend", message.backend || "");
        setStatus("识别完成。请检查公式，再在下方确认使用。", "success");
      }}
      if (message.type === "error") {{
        recognizeButton.disabled = false; progress.hidden = true;
        setStatus("识别失败：" + message.message + "。普通键盘输入仍可继续使用。", "error");
      }}
    }};
    sharedRuntime().listeners.add(state.runtimeListener);
  }}

  recognizeButton.onclick = () => {{
    try {{
      if (!state.hasContent) throw new Error("请先手写公式或上传图片。");
      recognizeButton.disabled = true;
      setStatus("正在准备图片…");
      const runtime = ensureWorker();
      if (runtime.ready) {{
        const tensor = prepareTensor(canvas);
        runtime.worker.postMessage({{type: "predict", buffer: tensor.buffer}}, [tensor.buffer]);
        setStatus("正在识别公式…");
      }} else if (!runtime.loading) {{
        runtime.loading = true;
        progress.hidden = false; progressBar.style.width = "2%";
        progressLabel.textContent = "首次使用需要下载约 100 MB 模型，请保持网络连接。";
        runtime.worker.postMessage({{
          type: "init", modelId: MODEL_ID, revision: MODEL_REVISION,
          // Texo's MaxPool graph currently fails on ONNX Runtime WebGPU.
          // Keep the tested WASM path as the default until that operator is supported.
          preferWebGPU: false
        }});
      }} else {{
        setStatus("模型正在下载，完成后会自动识别。");
      }}
    }} catch (error) {{
      recognizeButton.disabled = false;
      setStatus(error?.message ?? String(error), "error");
    }}
  }};
}}
"""


try:
    HANDWRITING_COMPONENT = st.components.v2.component(
        "handwritten_formula_editor",
        html=HANDWRITING_HTML,
        css=HANDWRITING_CSS,
        js=HANDWRITING_JS,
    )
except (AttributeError, RuntimeError):
    HANDWRITING_COMPONENT = None


def _state_value(state, name: str, default: str = "") -> str:
    if state is None:
        return default
    if isinstance(state, Mapping):
        return str(state.get(name, default) or default)
    return str(getattr(state, name, default) or default)


def _set_formula_value(key: str, value: str) -> None:
    current = st.session_state.get(key)
    if isinstance(current, Mapping):
        st.session_state[key] = {**current, "value": value}
    else:
        st.session_state[key] = value
    st.session_state.pop(f"{key}_repair_notice", None)
    st.session_state.pop(f"{key}_last_auto_source", None)


def _queue_formula_value(key: str, value: str) -> None:
    st.session_state[f"{key}_pending_handwriting_value"] = value
    st.session_state.pop(f"{key}_repair_notice", None)
    st.session_state.pop(f"{key}_last_auto_source", None)


def render_handwriting_input(
    key: str,
    context: str,
    target_key: str,
    *,
    allowed_symbols: Mapping[str, sp.Symbol] | Iterable[str | sp.Symbol] | None = None,
) -> HandwritingResult | None:
    """Render local handwriting recognition and optionally load its result."""
    if HANDWRITING_COMPONENT is None:
        st.info("当前浏览器不支持手写组件，请继续使用键盘输入。")
        return None

    state = st.session_state.get(key, {})
    latex = _state_value(state, "latex")
    try:
        result_state = HANDWRITING_COMPONENT(
            data={"latex": latex},
            default={
                "latex": latex,
                "status": "idle",
                "message": "",
                "source": "drawing",
                "backend": "",
            },
            key=key,
            on_latex_change=lambda: None,
            on_status_change=lambda: None,
            on_message_change=lambda: None,
            on_source_change=lambda: None,
            on_backend_change=lambda: None,
        )
    except (AttributeError, KeyError, RuntimeError, TypeError) as error:
        st.warning(f"手写组件没有成功加载：{error}。键盘输入不受影响。")
        return None

    latex = _state_value(result_state, "latex", latex)
    source = _state_value(result_state, "source", "drawing")
    if not latex.strip():
        return None

    result = convert_handwriting_result(
        latex,
        context=context,
        source=source,
    )
    st.markdown("**识别结果检查**")
    st.code(result.latex, language="latex")
    if result.status != "ready":
        for warning in result.warnings:
            st.warning(warning)
        st.caption("可以直接修改上方 LaTeX，或者回到画板重新书写。")
        return result

    st.code(result.math_input, language="text")
    for warning in result.warnings:
        st.warning(warning)

    analysis = analyze_formula(
        result.math_input,
        allowed_symbols,
        context=context,
    )
    if analysis.valid and context == "expression":
        try:
            expression = parse_math_expr(
                result.math_input,
                allowed_symbols,
                context=context,
            )
            st.latex(sp.latex(expression))
        except InputParseError:
            pass
    elif not analysis.valid:
        st.error(analysis.error_message or "识别结果暂时无法安全解析，请先修改。")

    use_col, discard_col = st.columns(2)
    if use_col.button(
        "使用此公式",
        key=f"{key}_use",
        type="primary",
        use_container_width=True,
        disabled=not analysis.valid,
    ):
        previous = st.session_state.get(target_key, "")
        if isinstance(previous, Mapping):
            previous = previous.get("value", "")
        st.session_state[f"{target_key}_handwriting_undo"] = str(previous)
        _queue_formula_value(target_key, result.math_input)
        st.success("公式已放入输入框。")
        st.rerun()
    if discard_col.button(
        "撤销上次载入",
        key=f"{key}_undo_load",
        use_container_width=True,
        disabled=f"{target_key}_handwriting_undo" not in st.session_state,
    ):
        _set_formula_value(
            target_key,
            st.session_state.pop(f"{target_key}_handwriting_undo"),
        )
        st.rerun()
    return result
