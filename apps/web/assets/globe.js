const RAD = Math.PI / 180;
export const wrapLongitude = lon => ((lon + 180) % 360 + 360) % 360 - 180;

function vector([lon, lat]) {
  const x = lon * RAD, y = lat * RAD;
  return [Math.cos(y) * Math.cos(x), Math.sin(y), Math.cos(y) * Math.sin(x)];
}

function dot(a, b) {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

export function globeProjection(width, height, camera, scale) {
  const normal = vector([camera.lon, camera.lat]);
  const east = vector([camera.lon + 90, 0]);
  const north = vector([camera.lon, camera.lat + 90]);
  const focal = Math.max(width, height) * 1.22;
  const distance = 1 + focal * RAD / scale;
  const radius = focal / Math.sqrt(distance * distance - 1);

  return {
    width, height, normal, east, north, focal, distance, radius,
    project(position) {
      const surface = vector(position);
      const facing = dot(normal, surface);
      if (facing < 1 / distance) return null;
      const zoom = focal / (distance - facing);
      return [width / 2 + dot(east, surface) * zoom, height / 2 - dot(north, surface) * zoom];
    },
    unproject(x, y) {
      const tx = (x - width / 2) / focal, ty = (height / 2 - y) / focal;
      const a = 1 + tx * tx + ty * ty;
      const discriminant = distance * distance - a * (distance * distance - 1);
      if (discriminant < 0) return null;
      const t = (distance - Math.sqrt(discriminant)) / a;
      const surface = normal.map((n, i) => (distance - t) * n + t * (tx * east[i] + ty * north[i]));
      return [Math.atan2(surface[2], surface[0]) / RAD,
        Math.asin(Math.max(-1, Math.min(1, surface[1]))) / RAD];
    },
  };
}

export function worldExtent(width, height) {
  const focal = Math.max(width, height) * 1.22;
  const radius = Math.min(width, height) * .425;
  const distance = Math.hypot(focal / radius, 1);
  return Math.min(width, height / .48) * (distance - 1) / (focal * RAD);
}

const vertex = `
  attribute vec2 aPosition;
  void main() {
    gl_Position = vec4(aPosition, 0.0, 1.0);
  }
`;

const fragment = `
  precision highp float;
  uniform vec2 uViewport;
  uniform vec3 uNormal;
  uniform vec3 uEast;
  uniform vec3 uNorth;
  uniform float uFocal;
  uniform float uDistance;
  uniform float uPixelRatio;
  uniform sampler2D uEarth;

  void main() {
    vec2 pixel = gl_FragCoord.xy - uViewport * 0.5;
    vec2 plane = pixel / uFocal;
    float a = 1.0 + dot(plane, plane);
    float radius = uFocal * inversesqrt(uDistance * uDistance - 1.0);
    float edge = length(pixel) - radius;
    float disc = uDistance * uDistance - a * (uDistance * uDistance - 1.0);
    vec2 screen = pixel / uViewport.y;
    float halo = exp(-max(edge, 0.0) / (15.0 * uPixelRatio));
    vec3 space = vec3(0.018, 0.055, 0.096) + vec3(0.01, 0.025, 0.037) * exp(-dot(screen, screen));
    vec2 cell = floor(pixel / (4.0 * uPixelRatio));
    float seed = fract(sin(dot(cell, vec2(127.1,311.7))) * 43758.5453);
    float star = step(0.981,seed) * (seed-0.981)*28.0 *
      (1.0-smoothstep(0.0,0.27,length(fract(pixel / (4.0*uPixelRatio))-0.5)));
    vec3 backdrop = space + vec3(0.07,0.34,0.58) * halo + vec3(0.6,0.8,1.0)*star
      + vec3(0.014,0.046,0.11)*exp(-max(edge,0.0)/(75.0*uPixelRatio));
    if (disc < 0.0) {
      gl_FragColor = vec4(backdrop, 1.0);
      return;
    }
    float hit = (uDistance - sqrt(disc)) / a;
    vec3 surface = normalize((uDistance - hit) * uNormal + hit * (plane.x * uEast + plane.y * uNorth));
    vec2 uv = vec2(atan(surface.z, surface.x) / 6.28318531 + 0.5,
                   0.5 - asin(clamp(surface.y, -1.0, 1.0)) / 3.14159265);
    vec3 base = texture2D(uEarth, uv).rgb;
    vec3 sun = normalize(uNormal - 0.68 * uEast + 0.8 * uNorth);
    float light = 0.51 + 0.49 * max(0.0, dot(surface, sun));
    float cosine = dot(surface, normalize(uDistance * uNormal - surface));
    float atmosphere = pow(1.0 - clamp(cosine, 0.0, 1.0), 3.1);
    vec3 ground = base * light * 0.91 + vec3(0.005, 0.035, 0.093) + vec3(0.12, 0.47, 0.79) * atmosphere;
    float coverage = smoothstep(0.0, 1.15 * uPixelRatio, -edge);
    gl_FragColor = vec4(mix(backdrop, ground, coverage), 1.0);
  }
`;

function shader(gl, kind, source) {
  const unit = gl.createShader(kind);
  gl.shaderSource(unit, source);
  gl.compileShader(unit);
  if (!gl.getShaderParameter(unit, gl.COMPILE_STATUS)) {
    gl.deleteShader(unit);
    throw new Error('Globe shader unavailable');
  }
  return unit;
}

function createRenderer(canvas) {
  const gl = canvas.getContext('webgl', {alpha:false, antialias:false, powerPreference:'low-power'});
  if (!gl) throw new Error('WebGL unavailable');
  const program = gl.createProgram();
  const vertexShader = shader(gl, gl.VERTEX_SHADER, vertex);
  const fragmentShader = shader(gl, gl.FRAGMENT_SHADER, fragment);
  gl.attachShader(program, vertexShader);
  gl.attachShader(program, fragmentShader);
  gl.linkProgram(program);
  gl.deleteShader(vertexShader);
  gl.deleteShader(fragmentShader);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error('Globe shader unavailable');
  gl.useProgram(program);
  const buffer = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 3,-1, -1,3]), gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program, 'aPosition');
  gl.enableVertexAttribArray(position);
  gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
  const texture = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const u = Object.fromEntries(['Viewport','Normal','East','North','Focal','Distance','PixelRatio','Earth']
    .map(name => [name, gl.getUniformLocation(program, 'u'+name)]));
  gl.uniform1i(u.Earth, 0);
  return {
    texture(image) {
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, image);
      if (gl.getError() !== gl.NO_ERROR) throw new Error('Imagery could not be loaded');
    },
    draw(p) {
      const ratio = Math.min(window.devicePixelRatio || 1, 1.6);
      const width = Math.max(1, Math.round(p.width * ratio));
      const height = Math.max(1, Math.round(p.height * ratio));
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width;
        canvas.height = height;
      }
      gl.viewport(0, 0, width, height);
      gl.uniform2f(u.Viewport, width, height);
      gl.uniform3fv(u.Normal, p.normal);
      gl.uniform3fv(u.East, p.east);
      gl.uniform3fv(u.North, p.north);
      gl.uniform1f(u.Focal, p.focal * ratio);
      gl.uniform1f(u.Distance, p.distance);
      gl.uniform1f(u.PixelRatio, ratio);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
  };
}

export function globeLayer(canvas, onState) {
  let renderer;
  let imageLoaded = false;
  function initialize() {
    try {
      renderer = createRenderer(canvas);
    } catch {
      renderer = null;
      onState('unavailable');
    }
  }
  const image = new Image();
  function applyImage() {
    if (!renderer || !imageLoaded) return;
    try {
      renderer.texture(image);
      onState('ready');
    } catch {
      renderer = null;
      onState('unavailable');
    }
  }
  image.onload = () => {
    imageLoaded = true;
    applyImage();
  };
  image.onerror = () => onState('unavailable');
  canvas.addEventListener('webglcontextlost', event => {
    event.preventDefault();
    renderer = null;
    onState('unavailable');
  });
  canvas.addEventListener('webglcontextrestored', () => {
    initialize();
    applyImage();
  });
  initialize();
  if (renderer) image.src = '/assets/earth-blue-marble.jpg';
  return {draw: projection => renderer?.draw(projection)};
}
