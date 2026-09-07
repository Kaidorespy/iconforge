"""IconForge Portal - Three.js visual interface."""

import json
import os
import threading
from pathlib import Path
import webview

from main import convert_image, load_config, save_config, VALID_EXTENSIONS, ALL_SIZES


class IconForgeAPI:
    def __init__(self):
        self.settings = load_config()
        self.window = None
        self.converting = False

    def get_settings(self):
        return self.settings

    def save_settings(self, settings):
        self.settings.update(settings)
        save_config(self.settings)

    def pick_output_dir(self):
        result = self.window.create_file_dialog(
            webview.FOLDER_DIALOG,
            directory=self.settings.get('output_dir') or str(Path.home())
        )
        if result and len(result) > 0:
            self.settings['output_dir'] = result[0]
            save_config(self.settings)
            return result[0]
        return None

    def browse_files(self):
        result = self.window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=True,
            file_types=('Image Files (*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp;*.tiff;*.tif;*.tga;*.ico)', 'All Files (*.*)')
        )
        if result:
            self._convert_files(list(result))
            return True
        return False

    def convert_files(self, filepaths):
        valid = [p for p in filepaths if p and Path(p).suffix.lower() in VALID_EXTENSIONS]
        if valid:
            self._convert_files(valid)

    def convert_from_data(self, files_data):
        """Handle files sent as base64 from JS when paths aren't available."""
        import base64
        import tempfile

        if self.converting or not files_data:
            return

        temp_paths = []
        for item in files_data:
            name = item.get('name', 'image.png')
            data = item.get('data', '')
            if ',' in data:
                data = data.split(',', 1)[1]
            try:
                raw = base64.b64decode(data)
                suffix = Path(name).suffix or '.png'
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
                    f.write(raw)
                    temp_paths.append(f.name)
            except Exception:
                pass

        if temp_paths:
            self._convert_files(temp_paths)

    def _convert_files(self, filepaths):
        if self.converting or not filepaths:
            return

        self.converting = True
        self.window.evaluate_js(f'window.startConversion({len(filepaths)})')

        def do_conversion():
            successes, failures = [], []
            sizes = sorted(self.settings.get('sizes', [256]), reverse=True)
            mode = self.settings.get('resize_mode', 'fit')
            fmt = self.settings.get('frame_format', 'bmp')
            out_dir = self.settings.get('output_dir')

            for filepath in filepaths:
                path = Path(filepath)
                try:
                    result = convert_image(filepath, sizes, mode, fmt, out_dir)
                    successes.append(str(result))
                except Exception as e:
                    failures.append({'name': path.name, 'error': str(e)})

            self.converting = False
            result = {'successes': successes, 'failures': failures}
            self.window.evaluate_js(f'window.conversionComplete({json.dumps(result)})')

        threading.Thread(target=do_conversion, daemon=True).start()

    def reveal_folder(self, path):
        folder = Path(path).parent if Path(path).is_file() else Path(path)
        if folder.exists():
            os.startfile(folder)

    def get_valid_extensions(self):
        return list(VALID_EXTENSIONS)

    def get_all_sizes(self):
        return ALL_SIZES


HTML = '''
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body {
  width: 100%; height: 100%;
  overflow: hidden;
  background: #0a0a14;
  font-family: 'Segoe UI', system-ui, sans-serif;
  user-select: none;
}
#canvas { position: fixed; top: 0; left: 0; width: 100%; height: 100%; z-index: 0; }
#canvas.off { display: none; }
.ui {
  position: fixed; top: 0; left: 0; width: 100%; height: 100%;
  z-index: 1; display: flex; flex-direction: column;
  pointer-events: none;
}
.header {
  padding: 16px 20px;
  display: flex; justify-content: space-between; align-items: center;
}
.title { font-size: 20px; font-weight: 600; color: rgba(255,255,255,0.9); }
.subtitle { font-size: 11px; color: rgba(255,255,255,0.4); margin-top: 4px; }
.controls { display: flex; gap: 8px; pointer-events: auto; }
.btn {
  background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.1);
  color: rgba(255,255,255,0.7); padding: 6px 12px; border-radius: 6px;
  font-size: 11px; cursor: pointer; transition: all 0.2s;
}
.btn:hover { background: rgba(255,255,255,0.15); color: #fff; }
.btn.small { padding: 6px 8px; font-size: 10px; }
.btn.active { background: rgba(100, 200, 255, 0.2); border-color: rgba(100, 200, 255, 0.4); }
.drop-zone {
  flex: 1; margin: 0 20px 20px;
  border: 2px dashed rgba(255,255,255,0.15);
  border-radius: 16px;
  display: flex; flex-direction: column;
  justify-content: center; align-items: center;
  transition: all 0.3s;
  pointer-events: auto;
  cursor: pointer;
}
.drop-zone.hover { border-color: rgba(100, 200, 255, 0.5); background: rgba(100, 200, 255, 0.05); }
.drop-zone.processing { border-color: rgba(100, 200, 255, 0.3); }
.drop-zone.success { border-color: rgba(100, 255, 150, 0.5); }
.drop-text { color: rgba(255,255,255,0.4); font-size: 13px; text-align: center; line-height: 1.6; }
.drop-text strong { color: rgba(255,255,255,0.7); font-weight: 500; }
.status { color: rgba(100, 200, 255, 0.8); font-size: 12px; margin-top: 12px; }
.status.success { color: rgba(100, 255, 150, 0.9); }
.settings {
  padding: 12px 20px 16px;
  display: flex; flex-wrap: wrap; gap: 12px;
  pointer-events: auto;
}
.setting-group { display: flex; align-items: center; gap: 8px; }
.setting-label { font-size: 11px; color: rgba(255,255,255,0.4); }
.setting-value {
  background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.1);
  color: rgba(255,255,255,0.8); padding: 4px 10px; border-radius: 4px;
  font-size: 11px; cursor: pointer; transition: all 0.2s;
}
.setting-value:hover { background: rgba(255,255,255,0.12); }
.setting-value.active { background: rgba(100, 200, 255, 0.2); border-color: rgba(100, 200, 255, 0.4); }
.sizes { display: flex; gap: 4px; }
.size-btn {
  background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.08);
  color: rgba(255,255,255,0.5); padding: 3px 6px; border-radius: 3px;
  font-size: 10px; cursor: pointer; transition: all 0.2s;
}
.size-btn.active { background: rgba(100, 200, 255, 0.2); border-color: rgba(100, 200, 255, 0.4); color: rgba(255,255,255,0.9); }
</style>
</head>
<body>
<canvas id="canvas"></canvas>
<div class="ui">
  <div class="header">
    <div>
      <div class="title">IconForge</div>
      <div class="subtitle">drop image → get .ico</div>
    </div>
    <div class="controls">
      <button class="btn small active" id="animBtn">on</button>
      <button class="btn" id="outputBtn">Output: source</button>
      <button class="btn" id="revealBtn" style="display:none">Reveal</button>
    </div>
  </div>
  <div class="drop-zone" id="dropZone">
    <div class="drop-text">
      <strong>Drop images here</strong><br>
      or click to browse
    </div>
    <div class="status" id="status"></div>
  </div>
  <div class="settings">
    <div class="setting-group">
      <span class="setting-label">Resize</span>
      <span class="setting-value" data-mode="fit">Fit</span>
      <span class="setting-value" data-mode="crop">Crop</span>
      <span class="setting-value" data-mode="squish">Squish</span>
    </div>
    <div class="setting-group">
      <span class="setting-label">Format</span>
      <span class="setting-value" data-format="bmp">BMP</span>
      <span class="setting-value" data-format="mixed">Mixed</span>
      <span class="setting-value" data-format="png">PNG</span>
    </div>
    <div class="setting-group">
      <span class="setting-label">Sizes</span>
      <div class="sizes" id="sizes"></div>
    </div>
  </div>
</div>

<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
let settings = {};
let lastOutputPath = null;
let state = 'idle';
let animationEnabled = true;

const canvas = document.getElementById('canvas');
const dropZone = document.getElementById('dropZone');
const statusEl = document.getElementById('status');
const outputBtn = document.getElementById('outputBtn');
const revealBtn = document.getElementById('revealBtn');
const animBtn = document.getElementById('animBtn');
const sizesEl = document.getElementById('sizes');

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 1000);
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setClearColor(0x0a0a14);
camera.position.z = 30;

const ringCount = 5;
const rings = [];
const particlesPerRing = 120;

for (let r = 0; r < ringCount; r++) {
  const radius = 8 + r * 3;
  const positions = new Float32Array(particlesPerRing * 3);
  const sizes = new Float32Array(particlesPerRing);

  for (let i = 0; i < particlesPerRing; i++) {
    const angle = (i / particlesPerRing) * Math.PI * 2;
    positions[i * 3] = Math.cos(angle) * radius;
    positions[i * 3 + 1] = Math.sin(angle) * radius;
    positions[i * 3 + 2] = (Math.random() - 0.5) * 2;
    sizes[i] = 1.5 + Math.random() * 1.5;
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute('size', new THREE.BufferAttribute(sizes, 1));

  const material = new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 },
      uIntensity: { value: 0.3 },
      uHue: { value: 0.55 + r * 0.02 }
    },
    vertexShader: `
      attribute float size;
      varying float vSize;
      void main() {
        vSize = size;
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = size * (150.0 / -mv.z);
        gl_Position = projectionMatrix * mv;
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uIntensity;
      uniform float uHue;
      varying float vSize;

      vec3 hsv2rgb(vec3 c) {
        vec4 K = vec4(1.0, 2.0/3.0, 1.0/3.0, 3.0);
        vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
        return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
      }

      void main() {
        float d = length(gl_PointCoord - 0.5);
        if (d > 0.5) discard;
        float glow = exp(-d * 4.0);
        vec3 color = hsv2rgb(vec3(uHue, 0.6, 0.9));
        float alpha = glow * uIntensity;
        gl_FragColor = vec4(color, alpha);
      }
    `,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false
  });

  const points = new THREE.Points(geometry, material);
  points.userData = { radius, baseSpeed: 0.15 - r * 0.02, direction: r % 2 === 0 ? 1 : -1 };
  scene.add(points);
  rings.push(points);
}

const coreGeometry = new THREE.IcosahedronGeometry(3, 2);
const coreMaterial = new THREE.ShaderMaterial({
  uniforms: {
    uTime: { value: 0 },
    uIntensity: { value: 0.4 }
  },
  vertexShader: `
    varying vec3 vNormal;
    void main() {
      vNormal = normalize(normalMatrix * normal);
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: `
    uniform float uTime;
    uniform float uIntensity;
    varying vec3 vNormal;
    void main() {
      float fresnel = pow(1.0 - abs(dot(vNormal, vec3(0.0, 0.0, 1.0))), 2.0);
      vec3 color = vec3(0.3, 0.6, 1.0);
      float alpha = fresnel * uIntensity * 0.6;
      gl_FragColor = vec4(color, alpha);
    }
  `,
  transparent: true,
  blending: THREE.AdditiveBlending,
  depthWrite: false,
  side: THREE.DoubleSide
});
const core = new THREE.Mesh(coreGeometry, coreMaterial);
scene.add(core);

let targetIntensity = 0.3;
let targetSpeed = 1;
let currentIntensity = 0.3;
let currentSpeed = 1;

window.portalState = function(newState) {
  state = newState;
  if (state === 'hover') {
    targetIntensity = 0.6;
    targetSpeed = 1.5;
    dropZone.classList.add('hover');
  } else if (state === 'processing') {
    targetIntensity = 0.8;
    targetSpeed = 3;
    dropZone.classList.remove('hover');
    dropZone.classList.add('processing');
  } else if (state === 'success') {
    targetIntensity = 1.0;
    targetSpeed = 0.3;
    dropZone.classList.remove('processing');
    dropZone.classList.add('success');
    setTimeout(() => {
      dropZone.classList.remove('success');
      window.portalState('idle');
    }, 2000);
  } else {
    targetIntensity = 0.3;
    targetSpeed = 1;
    dropZone.classList.remove('hover', 'processing', 'success');
  }
};

window.startConversion = function(count) {
  statusEl.textContent = `Converting ${count} file${count === 1 ? '' : 's'}...`;
  statusEl.className = 'status';
  window.portalState('processing');
};

window.conversionComplete = function(result) {
  const { successes, failures } = result;
  if (successes.length > 0) {
    lastOutputPath = successes[successes.length - 1];
    revealBtn.style.display = 'block';
    const s = successes.length === 1 ? '' : 's';
    statusEl.textContent = `Converted ${successes.length} file${s}`;
    statusEl.className = 'status success';
    window.portalState('success');
  }
  if (failures.length > 0) {
    statusEl.textContent = `${successes.length} ok, ${failures.length} failed`;
    statusEl.className = 'status';
    window.portalState('idle');
  }
};

function animate(time) {
  requestAnimationFrame(animate);
  if (!animationEnabled) return;

  currentIntensity += (targetIntensity - currentIntensity) * 0.05;
  currentSpeed += (targetSpeed - currentSpeed) * 0.05;

  const t = time * 0.001;

  rings.forEach((ring, i) => {
    const { baseSpeed, direction } = ring.userData;
    ring.rotation.z += baseSpeed * currentSpeed * direction * 0.01;
    ring.material.uniforms.uTime.value = t;
    ring.material.uniforms.uIntensity.value = currentIntensity;

    const positions = ring.geometry.attributes.position.array;
    const radius = ring.userData.radius;
    for (let j = 0; j < particlesPerRing; j++) {
      const baseAngle = (j / particlesPerRing) * Math.PI * 2;
      const wobble = Math.sin(t * 2 + j * 0.1 + i) * 0.5 * currentIntensity;
      const r = radius + wobble;
      positions[j * 3] = Math.cos(baseAngle + ring.rotation.z) * r;
      positions[j * 3 + 1] = Math.sin(baseAngle + ring.rotation.z) * r;
      positions[j * 3 + 2] = Math.sin(t + j * 0.2) * currentIntensity;
    }
    ring.geometry.attributes.position.needsUpdate = true;
  });

  core.rotation.x = t * 0.2;
  core.rotation.y = t * 0.3;
  core.material.uniforms.uTime.value = t;
  core.material.uniforms.uIntensity.value = currentIntensity;
  const scale = 1 + Math.sin(t * 2) * 0.1 * currentIntensity;
  core.scale.set(scale, scale, scale);

  renderer.render(scene, camera);
}
animate(0);

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

animBtn.addEventListener('click', () => {
  animationEnabled = !animationEnabled;
  animBtn.textContent = animationEnabled ? 'on' : 'off';
  animBtn.classList.toggle('active', animationEnabled);
  canvas.classList.toggle('off', !animationEnabled);
});

async function init() {
  settings = await pywebview.api.get_settings();
  updateUI();

  const allSizes = await pywebview.api.get_all_sizes();
  sizesEl.innerHTML = allSizes.map(([size]) =>
    `<span class="size-btn ${settings.sizes.includes(size) ? 'active' : ''}" data-size="${size}">${size}</span>`
  ).join('');
}

function updateUI() {
  document.querySelectorAll('[data-mode]').forEach(el => {
    el.classList.toggle('active', el.dataset.mode === settings.resize_mode);
  });
  document.querySelectorAll('[data-format]').forEach(el => {
    el.classList.toggle('active', el.dataset.format === settings.frame_format);
  });
  document.querySelectorAll('[data-size]').forEach(el => {
    el.classList.toggle('active', settings.sizes.includes(parseInt(el.dataset.size)));
  });

  if (settings.output_dir) {
    const parts = settings.output_dir.split(/[\\/]/);
    outputBtn.textContent = 'Output: ' + parts[parts.length - 1];
  } else {
    outputBtn.textContent = 'Output: source';
  }
}

document.querySelectorAll('[data-mode]').forEach(el => {
  el.addEventListener('click', async () => {
    settings.resize_mode = el.dataset.mode;
    await pywebview.api.save_settings({ resize_mode: settings.resize_mode });
    updateUI();
  });
});

document.querySelectorAll('[data-format]').forEach(el => {
  el.addEventListener('click', async () => {
    settings.frame_format = el.dataset.format;
    await pywebview.api.save_settings({ frame_format: settings.frame_format });
    updateUI();
  });
});

sizesEl.addEventListener('click', async (e) => {
  if (e.target.dataset.size) {
    const size = parseInt(e.target.dataset.size);
    if (settings.sizes.includes(size)) {
      if (settings.sizes.length > 1) {
        settings.sizes = settings.sizes.filter(s => s !== size);
      }
    } else {
      settings.sizes.push(size);
    }
    await pywebview.api.save_settings({ sizes: settings.sizes });
    updateUI();
  }
});

outputBtn.addEventListener('click', async () => {
  const dir = await pywebview.api.pick_output_dir();
  if (dir) {
    settings.output_dir = dir;
    updateUI();
  }
});

revealBtn.addEventListener('click', () => {
  if (lastOutputPath) pywebview.api.reveal_folder(lastOutputPath);
});

dropZone.addEventListener('click', async () => {
  await pywebview.api.browse_files();
});

document.addEventListener('dragenter', (e) => { e.preventDefault(); window.portalState('hover'); });
document.addEventListener('dragover', (e) => { e.preventDefault(); });
document.addEventListener('dragleave', (e) => {
  if (!e.relatedTarget || e.relatedTarget === document.documentElement) window.portalState('idle');
});
document.addEventListener('drop', async (e) => {
  e.preventDefault();
  const files = Array.from(e.dataTransfer.files).filter(f => f.type.startsWith('image/'));
  if (files.length === 0) {
    window.portalState('idle');
    return;
  }

  const filesData = [];
  for (const file of files) {
    const data = await new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.readAsDataURL(file);
    });
    filesData.push({ name: file.name, data });
  }

  await pywebview.api.convert_from_data(filesData);
});

window.addEventListener('pywebviewready', init);
</script>
</body>
</html>
'''


def main():
    api = IconForgeAPI()
    window = webview.create_window(
        'IconForge',
        html=HTML,
        width=480,
        height=520,
        min_size=(400, 450),
        background_color='#0a0a14',
        js_api=api
    )
    api.window = window
    webview.start()


if __name__ == '__main__':
    main()
