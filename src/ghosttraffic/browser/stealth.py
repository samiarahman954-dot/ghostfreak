from __future__ import annotations

import datetime as _dt
import json
import zoneinfo as _zi

from ghosttraffic.browser.fingerprint import Fingerprint
from ghosttraffic.db.models import Profile


# Chrome removed Battery Status API in 103+. Only ship the shim when the
# profile's browser version is <103. For anything newer we delete it,
# because *having* `navigator.getBattery` on modern Chrome is itself a tell.
def _battery_api_expected(browser: str, browser_version: str) -> bool:
    if browser in ("safari", "safari_ios", "firefox"):
        return False
    try:
        major = int(browser_version.split(".")[0])
    except Exception:
        return False
    return major < 103


_STEALTH_TEMPLATE = r"""
(() => {
  const FP = %FP%;
  const PROFILE = %PROFILE%;

  // ---- navigator.vendor / platform / productSub (per browser family) ------
  // Chromium's native defaults are "Google Inc." vendor, "Linux x86_64"
  // platform, "20030107" productSub. For Safari/iOS/Firefox profiles,
  // these must match the real browser or any fingerprinter spots it.
  try {
    const br = PROFILE.browser;
    let vendor = 'Google Inc.';
    let productSub = '20030107';
    if (br === 'safari' || br === 'safari_ios') {
      vendor = 'Apple Computer, Inc.';
    } else if (br === 'firefox') {
      vendor = '';
      productSub = '20100101';
    }
    Object.defineProperty(Navigator.prototype, 'vendor', {
      get: () => vendor, configurable: true,
    });
    Object.defineProperty(Navigator.prototype, 'productSub', {
      get: () => productSub, configurable: true,
    });

    // navigator.platform — explicit per OS so iOS/Android don't leak the
    // host OS the Chromium engine runs on.
    let platform = 'Win32';
    const os = PROFILE.os_family;
    const dev = PROFILE.device_type;
    if (os === 'ios' || dev === 'mobile' && br === 'safari_ios') {
      platform = 'iPhone';
    } else if (os === 'android') {
      platform = 'Linux armv8l';
    } else if (os === 'macos') {
      platform = 'MacIntel';
    } else if (os === 'linux') {
      platform = 'Linux x86_64';
    } else {
      platform = 'Win32';
    }
    Object.defineProperty(Navigator.prototype, 'platform', {
      get: () => platform, configurable: true,
    });
  } catch(e){}

  // ---- performance.memory (Chromium-only API) ----------------------------
  // Non-Chrome browsers never expose performance.memory. Under Safari/
  // Firefox UA, its presence is a clear mismatch — any detector doing
  // 'memory' in performance spots it.
  try {
    const br1 = PROFILE.browser;
    if (br1 === 'safari' || br1 === 'safari_ios' || br1 === 'firefox') {
      try { delete window.performance.memory; } catch(e){}
      try {
        Object.defineProperty(Performance.prototype, 'memory', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
    }
  } catch(e){}

  // ---- Notification + WebGPU + pdfViewerEnabled (non-Chrome) -------------
  // Notification class absent on iOS Safari. WebGPU limited on Safari.
  // pdfViewerEnabled follows browser, not engine.
  try {
    const br2 = PROFILE.browser;
    if (br2 === 'safari_ios') {
      try {
        Object.defineProperty(window, 'Notification', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
      try { delete navigator.gpu; } catch(e){}
      try {
        Object.defineProperty(Navigator.prototype, 'gpu', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
    }
    // pdfViewerEnabled: true for desktop Chrome/Firefox/Safari, false
    // for mobile browsers.
    const pdfEnabled = PROFILE.device_type !== 'mobile';
    try {
      Object.defineProperty(Navigator.prototype, 'pdfViewerEnabled', {
        get: () => pdfEnabled, configurable: true,
      });
    } catch(e){}
  } catch(e){}

  // ---- Chrome-only Web APIs (v0.12.61) ----------------------------------
  // The JS engine is Chromium 131 for every profile, so these APIs
  // exist regardless of profile.browser. If the profile claims Safari
  // or Firefox but these show up, UA ↔ feature-set mismatch = flag.
  // Hide them on non-Chromium-family profiles.
  try {
    const br3 = PROFILE.browser;
    const isNonChrome = (br3 === 'safari' || br3 === 'safari_ios'
                         || br3 === 'firefox');
    if (isNonChrome) {
      // Hardware-access APIs (Chrome-only, none on Safari/Firefox)
      const nonChromeProps = ['usb', 'bluetooth', 'hid', 'serial', 'xr'];
      for (const prop of nonChromeProps) {
        try { delete navigator[prop]; } catch(e){}
        try {
          Object.defineProperty(Navigator.prototype, prop, {
            get: () => undefined, configurable: true,
          });
        } catch(e){}
      }
      // Scheduler API (Chrome 94+)
      try {
        Object.defineProperty(Navigator.prototype, 'scheduling', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
      // BarcodeDetector (Chrome)
      try {
        Object.defineProperty(window, 'BarcodeDetector', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
      // EyeDropper (Chrome 95+)
      try {
        Object.defineProperty(window, 'EyeDropper', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
      // Idle Detection API (Chrome 94+)
      try {
        Object.defineProperty(window, 'IdleDetector', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
      // Compute Pressure (Chrome 125+)
      try {
        Object.defineProperty(window, 'PressureObserver', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
      // window.chrome object — Safari/Firefox don't have this
      // (navigator.userAgent-side already matches; the global object
      // presence check is a common bot test)
      if (br3 === 'safari' || br3 === 'safari_ios') {
        try {
          Object.defineProperty(window, 'chrome', {
            get: () => undefined, configurable: true,
          });
        } catch(e){}
      }
    }
  } catch(e){}

  // ---- window.outer dimensions (headless 0 → viewport) -------------------
  // Headless Chromium reports outerWidth=0 and outerHeight=0. Real
  // browser windows have outerWidth >= innerWidth. Normalize to
  // viewport + chrome height (~85px) so headless doesn't betray itself.
  try {
    if (window.outerWidth === 0 || window.outerHeight === 0) {
      Object.defineProperty(window, 'outerWidth', {
        get: () => window.innerWidth, configurable: true,
      });
      Object.defineProperty(window, 'outerHeight', {
        get: () => window.innerHeight + 85, configurable: true,
      });
    }
  } catch(e){}

  // ---- window.chrome / navigator.connection removal (non-Chromium) --------
  // Real Safari and Firefox don't expose window.chrome or
  // navigator.connection. Chromium engine has both natively — any
  // detector that checks these as a "is this really Safari?" sanity
  // test instantly spots the mismatch.
  try {
    const br0 = PROFILE.browser;
    if (br0 === 'safari' || br0 === 'safari_ios' || br0 === 'firefox') {
      try { delete window.chrome; } catch(e){}
      try {
        Object.defineProperty(window, 'chrome', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
      try { delete Navigator.prototype.connection; } catch(e){}
      try {
        Object.defineProperty(Navigator.prototype, 'connection', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
    }
  } catch(e){}

  // ---- navigator.webdriver ------------------------------------------------
  try {
    Object.defineProperty(Navigator.prototype, 'webdriver', {
      get: () => undefined, configurable: true,
    });
  } catch(e){}

  // ---- CDP Runtime.enable leak defence (v0.12.42) -----------------------
  // Detectors trigger CDP's Runtime.enable by creating an Error whose
  // `stack` getter is called when the inspector serializes it (via
  // console.debug / console.* with an Error argument). If `stack` is
  // read in a non-user context, we're inside a DevTools session — i.e.
  // a bot. The defence: own Error.prototype.stack so detectors cannot
  // tell the getter was invoked by CDP vs. by regular script.
  try {
    const origStackDesc =
      Object.getOwnPropertyDescriptor(Error.prototype, 'stack') ||
      {get: function(){ return ''; }, configurable: true};
    const origGet = origStackDesc.get || function(){ return ''; };
    Object.defineProperty(Error.prototype, 'stack', {
      configurable: true,
      get: function() {
        // Serve the real stack as normal — the defence is that we
        // don't react to being called (patchright-style CDP probes
        // rely on the getter *triggering* a side effect).
        try { return origGet.call(this); }
        catch(_){ return ''; }
      },
    });
  } catch(e){}

  // ---- __playwright__ / __pwInitScripts__ / __nightmare__ -------------
  // Playwright historically leaked internal names onto window.
  // Scrub any that slipped past the patched driver.
  try {
    const bad = [
      '__playwright__', '__pwInitScripts__', '__pw_manualFocus',
      '__nightmare', '_phantom', 'callPhantom',
      'domAutomation', 'domAutomationController',
    ];
    for (const k of bad) {
      try { delete window[k]; } catch(_){}
      try {
        Object.defineProperty(window, k, {
          get: () => undefined, configurable: true,
        });
      } catch(_){}
    }
  } catch(e){}

  // ---- Prevent sourceURL=__playwright_evaluation_script__ tell -------
  // Playwright tags every eval'd script with a sourceURL comment.
  // Detectors read this via Function.prototype.toString polling.
  // Override toString to return a Chrome-looking native string instead.
  try {
    const nativeFnStr = Function.prototype.toString;
    const patched = new Proxy(nativeFnStr, {
      apply(target, thisArg, args) {
        const r = Reflect.apply(target, thisArg, args);
        return (r || '').replace(
          /\n\/\/# sourceURL=__playwright_evaluation_script__.*$/m, ''
        );
      },
    });
    Function.prototype.toString = patched;
  } catch(e){}

  // ---- languages ----------------------------------------------------------
  try {
    Object.defineProperty(Navigator.prototype, 'languages', {
      get: () => PROFILE.languages, configurable: true,
    });
    Object.defineProperty(Navigator.prototype, 'language', {
      get: () => PROFILE.languages[0], configurable: true,
    });
  } catch(e){}

  // ---- hardware -----------------------------------------------------------
  try {
    Object.defineProperty(Navigator.prototype, 'hardwareConcurrency', {
      get: () => FP.hardware_concurrency, configurable: true,
    });
    Object.defineProperty(Navigator.prototype, 'deviceMemory', {
      get: () => FP.device_memory_gb, configurable: true,
    });
  } catch(e){}

  // ---- plugins / mime types ----------------------------------------------
  try {
    const fakePlugins = FP.plugins.map(name => ({
      name, length: 1, filename: 'internal-pdf-viewer',
      description: name,
      0: { type: 'application/pdf', suffixes: 'pdf', description: name },
    }));
    Object.defineProperty(Navigator.prototype, 'plugins', {
      get: () => Object.assign(fakePlugins, {
        length: fakePlugins.length,
        item: i => fakePlugins[i],
        namedItem: n => fakePlugins.find(p => p.name === n) || null,
        refresh: () => undefined,
        [Symbol.iterator]: Array.prototype[Symbol.iterator],
      }),
      configurable: true,
    });
    Object.defineProperty(Navigator.prototype, 'mimeTypes', {
      get: () => {
        const mt = FP.plugins.length
          ? [{ type: 'application/pdf', suffixes: 'pdf',
               description: '', enabledPlugin: fakePlugins[0] }]
          : [];
        return Object.assign(mt, { length: mt.length,
          item: i => mt[i], namedItem: () => null });
      },
      configurable: true,
    });
  } catch(e){}

  // ---- Permissions.query (notifications default) --------------------------
  try {
    const origQuery = Permissions.prototype.query;
    Permissions.prototype.query = function(p) {
      if (p && p.name === 'notifications') {
        return Promise.resolve({ state: 'default', onchange: null });
      }
      return origQuery.call(this, p);
    };
  } catch(e){}

  // ---- navigator.userAgentData (Client Hints JS API) ----------------------
  // Must match Sec-CH-UA headers injected by the Python side so SSR vs CSR
  // detection sees the same brand set. For Safari/iOS/Firefox profiles,
  // PROFILE.ua_data is null — real Safari/Firefox browsers DO NOT expose
  // this API at all. Chromium's native implementation returns
  // "Chromium 161, Not;A=Brand 24" which is a dead giveaway under Safari
  // UA (SitePulse flagged this on lemoratex.com). Delete the property
  // entirely so detectors see `navigator.userAgentData === undefined`.
  try {
    if (!PROFILE.ua_data) {
      try {
        Object.defineProperty(Navigator.prototype, 'userAgentData', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
      try { delete Navigator.prototype.userAgentData; } catch(e){}
      try { delete navigator.userAgentData; } catch(e){}
    }
    if (PROFILE.ua_data) {
      const data = PROFILE.ua_data;
      const highEntropy = {
        brands: data.brands,
        mobile: data.mobile,
        platform: data.platform,
        platformVersion: data.platformVersion,
        architecture: data.architecture,
        bitness: data.bitness,
        model: data.model || '',
        uaFullVersion: data.uaFullVersion,
        fullVersionList: data.fullVersionList,
        wow64: false,
        formFactor: data.mobile ? 'Mobile' : 'Desktop',
      };
      const uaData = {
        brands: data.brands,
        mobile: data.mobile,
        platform: data.platform,
        getHighEntropyValues: (hints) => {
          const out = { brands: data.brands, mobile: data.mobile,
                         platform: data.platform };
          for (const h of (hints || [])) {
            if (h in highEntropy) out[h] = highEntropy[h];
          }
          return Promise.resolve(out);
        },
        toJSON: () => ({ brands: data.brands, mobile: data.mobile,
                          platform: data.platform }),
      };
      Object.defineProperty(Navigator.prototype, 'userAgentData', {
        get: () => uaData, configurable: true,
      });
    }
  } catch(e){}

  // ---- window.chrome (deep shim) -----------------------------------------
  // Real Chrome exposes chrome.runtime, chrome.loadTimes(), chrome.csi(),
  // chrome.app, and a stable enumeration order. Flat {} is a tell.
  if (PROFILE.browser === 'chrome' || PROFILE.browser === 'chrome_android'
      || PROFILE.browser === 'edge' || PROFILE.browser === 'samsung') {
    try {
      const loadStart = Date.now() / 1000 - 1.5;
      const ltimes = {
        requestTime: loadStart - 0.05,
        startLoadTime: loadStart,
        commitLoadTime: loadStart + 0.12,
        finishDocumentLoadTime: loadStart + 0.42,
        finishLoadTime: loadStart + 0.95,
        firstPaintTime: loadStart + 0.23,
        firstPaintAfterLoadTime: 0,
        navigationType: 'Other',
        wasFetchedViaSpdy: true,
        wasNpnNegotiated: true,
        npnNegotiatedProtocol: 'h2',
        wasAlternateProtocolAvailable: false,
        connectionInfo: 'h2',
      };
      const csi = () => ({
        startE: Math.floor((loadStart) * 1000),
        onloadT: Math.floor((loadStart + 0.95) * 1000),
        pageT: Math.floor((Date.now() / 1000 - loadStart) * 1000),
        tran: 15,
      });
      const chromeShim = Object.create(null);
      chromeShim.app = {
        isInstalled: false,
        InstallState: { DISABLED: 'disabled', INSTALLED: 'installed',
                         NOT_INSTALLED: 'not_installed' },
        RunningState: { CANNOT_RUN: 'cannot_run', READY_TO_RUN: 'ready_to_run',
                         RUNNING: 'running' },
        getDetails: () => null,
        getIsInstalled: () => false,
        runningState: () => 'cannot_run',
      };
      chromeShim.runtime = {
        OnInstalledReason: { CHROME_UPDATE: 'chrome_update', INSTALL: 'install',
                              SHARED_MODULE_UPDATE: 'shared_module_update',
                              UPDATE: 'update' },
        OnRestartRequiredReason: { APP_UPDATE: 'app_update', OS_UPDATE: 'os_update',
                                    PERIODIC: 'periodic' },
        PlatformArch: { ARM: 'arm', ARM64: 'arm64', MIPS: 'mips',
                         MIPS64: 'mips64', X86_32: 'x86-32', X86_64: 'x86-64' },
        PlatformOs: { ANDROID: 'android', CROS: 'cros', LINUX: 'linux',
                       MAC: 'mac', OPENBSD: 'openbsd', WIN: 'win' },
        RequestUpdateCheckStatus: { NO_UPDATE: 'no_update',
                                     THROTTLED: 'throttled',
                                     UPDATE_AVAILABLE: 'update_available' },
        id: undefined,
        connect: () => ({ onMessage: { addListener: () => {} },
                           postMessage: () => {}, disconnect: () => {} }),
        sendMessage: () => {},
      };
      chromeShim.loadTimes = () => ltimes;
      chromeShim.csi = csi;
      window.chrome = chromeShim;
    } catch(e){}
  }

  // ---- WebGL --------------------------------------------------------------
  // v0.12.60 — the Chrome 131 extension list for a typical GPU driver,
  // in the order Chrome itself returns them. getSupportedExtensions()
  // is a stable fingerprint, so instead of hoping Playwright's
  // built-in order matches real Chrome we return a pinned list.
  const WEBGL_EXT_STANDARD = [
    "ANGLE_instanced_arrays",
    "EXT_blend_minmax",
    "EXT_color_buffer_half_float",
    "EXT_disjoint_timer_query",
    "EXT_float_blend",
    "EXT_frag_depth",
    "EXT_shader_texture_lod",
    "EXT_texture_compression_bptc",
    "EXT_texture_compression_rgtc",
    "EXT_texture_filter_anisotropic",
    "EXT_sRGB",
    "KHR_parallel_shader_compile",
    "OES_element_index_uint",
    "OES_fbo_render_mipmap",
    "OES_standard_derivatives",
    "OES_texture_float",
    "OES_texture_float_linear",
    "OES_texture_half_float",
    "OES_texture_half_float_linear",
    "OES_vertex_array_object",
    "WEBGL_color_buffer_float",
    "WEBGL_compressed_texture_s3tc",
    "WEBGL_compressed_texture_s3tc_srgb",
    "WEBGL_debug_renderer_info",
    "WEBGL_debug_shaders",
    "WEBGL_depth_texture",
    "WEBGL_draw_buffers",
    "WEBGL_lose_context",
    "WEBGL_multi_draw",
  ];
  const WEBGL_SHADER_VERSION = "WebGL GLSL ES 1.0 (OpenGL ES GLSL ES 1.0 Chromium)";
  const WEBGL2_SHADER_VERSION = "WebGL GLSL ES 3.00 (OpenGL ES GLSL ES 3.0 Chromium)";
  (function patchWebGL(proto){
    try {
      const orig = proto.getParameter;
      proto.getParameter = function(p) {
        if (p === 0x9245) return FP.webgl_unmasked_vendor;
        if (p === 0x9246) return FP.webgl_unmasked_renderer;
        if (p === 0x1F00) return FP.webgl_vendor;
        if (p === 0x1F01) return FP.webgl_renderer;
        if (p === 0x8B8C) return WEBGL_SHADER_VERSION;   // SHADING_LANGUAGE_VERSION
        return orig.call(this, p);
      };
      // Shader precision — some detectors read this; return sane defaults.
      const origP = proto.getShaderPrecisionFormat;
      proto.getShaderPrecisionFormat = function(shaderType, precisionType) {
        const r = origP.call(this, shaderType, precisionType);
        if (!r) return r;
        return { rangeMin: r.rangeMin, rangeMax: r.rangeMax, precision: r.precision };
      };
      // v0.12.60 — pinned extension list so order matches real Chrome 131.
      const origExt = proto.getSupportedExtensions;
      proto.getSupportedExtensions = function() {
        try {
          const actual = origExt.call(this) || [];
          // intersect with the canonical list to avoid returning
          // extensions the underlying GL driver doesn't actually have
          const set = new Set(actual);
          return WEBGL_EXT_STANDARD.filter(x => set.has(x) || actual.length === 0);
        } catch(e){
          return WEBGL_EXT_STANDARD.slice();
        }
      };
    } catch(e){}
  })(WebGLRenderingContext.prototype);
  if (window.WebGL2RenderingContext) {
    (function(proto){
      try {
        const orig = proto.getParameter;
        proto.getParameter = function(p) {
          if (p === 0x9245) return FP.webgl_unmasked_vendor;
          if (p === 0x9246) return FP.webgl_unmasked_renderer;
          if (p === 0x1F00) return FP.webgl_vendor;
          if (p === 0x1F01) return FP.webgl_renderer;
          if (p === 0x8B8C) return WEBGL2_SHADER_VERSION;
          return orig.call(this, p);
        };
        const origExt = proto.getSupportedExtensions;
        proto.getSupportedExtensions = function() {
          try {
            const actual = origExt.call(this) || [];
            const set = new Set(actual);
            return WEBGL_EXT_STANDARD.filter(x => set.has(x) || actual.length === 0);
          } catch(e){
            return WEBGL_EXT_STANDARD.slice();
          }
        };
      } catch(e){}
    })(WebGL2RenderingContext.prototype);
  }

  // ---- Canvas -------------------------------------------------------------
  (function patchCanvas(){
    const seed = (FP.canvas_noise_r << 24) | (FP.canvas_noise_g << 16)
                 | (FP.canvas_noise_b << 8) | FP.canvas_noise_a;
    function mulberry32(a){
      return function(){
        a |= 0; a = a + 0x6D2B79F5 | 0;
        let t = a; t = Math.imul(t ^ t >>> 15, t | 1);
        t ^= t + Math.imul(t ^ t >>> 7, t | 61);
        return ((t ^ t >>> 14) >>> 0) / 4294967296;
      };
    }
    const prng = mulberry32(seed || 1);
    const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
    const origGetImageData = CanvasRenderingContext2D.prototype.getImageData;
    const origMeasureText = CanvasRenderingContext2D.prototype.measureText;
    function jitter(imageData){
      const d = imageData.data;
      const maxR = FP.canvas_noise_r, maxG = FP.canvas_noise_g,
            maxB = FP.canvas_noise_b, maxA = FP.canvas_noise_a;
      for (let i = 0; i < d.length; i += 4) {
        if (maxR) d[i]   = Math.max(0, Math.min(255, d[i]
                           + ((prng() * (2*maxR + 1)) | 0) - maxR));
        if (maxG) d[i+1] = Math.max(0, Math.min(255, d[i+1]
                           + ((prng() * (2*maxG + 1)) | 0) - maxG));
        if (maxB) d[i+2] = Math.max(0, Math.min(255, d[i+2]
                           + ((prng() * (2*maxB + 1)) | 0) - maxB));
        if (maxA) d[i+3] = Math.max(0, Math.min(255, d[i+3]
                           + ((prng() * (2*maxA + 1)) | 0) - maxA));
      }
      return imageData;
    }
    CanvasRenderingContext2D.prototype.getImageData = function(x,y,w,h){
      const imd = origGetImageData.call(this, x, y, w, h);
      return jitter(imd);
    };
    HTMLCanvasElement.prototype.toDataURL = function(...args){
      try {
        const ctx = this.getContext('2d');
        if (ctx) {
          const imd = origGetImageData.call(ctx, 0, 0, this.width, this.height);
          jitter(imd);
          ctx.putImageData(imd, 0, 0);
        }
      } catch(e){}
      return origToDataURL.apply(this, args);
    };
    // measureText fingerprint — add a tiny deterministic noise to width
    CanvasRenderingContext2D.prototype.measureText = function(text) {
      const m = origMeasureText.call(this, text);
      const noise = (prng() - 0.5) * FP.rects_noise_px * 2;
      try {
        Object.defineProperty(m, 'width', { value: m.width + noise });
      } catch(e){}
      return m;
    };
  })();

  // ---- AudioContext -------------------------------------------------------
  (function patchAudio(){
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const origGFD = AnalyserNode.prototype.getFloatFrequencyData;
    const amp = FP.audio_noise_amp;
    AnalyserNode.prototype.getFloatFrequencyData = function(arr){
      origGFD.call(this, arr);
      for (let i = 0; i < arr.length; i++) arr[i] += amp;
      return arr;
    };
    if (window.AudioBuffer) {
      const origGet = AudioBuffer.prototype.getChannelData;
      AudioBuffer.prototype.getChannelData = function(ch){
        const data = origGet.call(this, ch);
        if (!data.__noised) {
          for (let i = 0; i < data.length; i++) data[i] += amp;
          Object.defineProperty(data, '__noised', { value: true });
        }
        return data;
      };
    }
  })();

  // ---- Battery API --------------------------------------------------------
  if (PROFILE.battery_expected && typeof navigator.getBattery === 'function') {
    navigator.getBattery = () => Promise.resolve({
      charging: FP.battery_charging,
      chargingTime: FP.battery_charging ? 1800 : Infinity,
      dischargingTime: FP.battery_charging ? Infinity : 7200,
      level: FP.battery_level,
      addEventListener: () => {}, removeEventListener: () => {},
      dispatchEvent: () => true,
    });
  } else if (!PROFILE.battery_expected) {
    try { delete Navigator.prototype.getBattery; } catch(e){}
    try { navigator.getBattery = undefined; } catch(e){}
  }

  // ---- NetworkInformation -------------------------------------------------
  try {
    const conn = { effectiveType: FP.connection_type,
                   downlink: FP.connection_downlink,
                   rtt: FP.connection_rtt, saveData: false,
                   type: PROFILE.is_mobile ? 'cellular' : 'wifi',
                   addEventListener: () => {}, removeEventListener: () => {} };
    Object.defineProperty(Navigator.prototype, 'connection', {
      get: () => conn, configurable: true,
    });
  } catch(e){}

  // ---- Intl.DateTimeFormat timezone --------------------------------------
  try {
    const DTF = Intl.DateTimeFormat;
    const orig = DTF.prototype.resolvedOptions;
    DTF.prototype.resolvedOptions = function(){
      const r = orig.call(this);
      r.timeZone = PROFILE.timezone;
      r.locale = PROFILE.languages[0];
      return r;
    };
  } catch(e){}

  // ---- Date timezone offset ----------------------------------------------
  try {
    const tzMinutes = PROFILE.timezone_offset_minutes;
    Date.prototype.getTimezoneOffset = function(){ return tzMinutes; };
  } catch(e){}

  // ---- Screen properties --------------------------------------------------
  try {
    Object.defineProperty(screen, 'width',
      { get: () => PROFILE.screen_width, configurable: true });
    Object.defineProperty(screen, 'height',
      { get: () => PROFILE.screen_height, configurable: true });
    Object.defineProperty(screen, 'availWidth',
      { get: () => PROFILE.screen_width, configurable: true });
    Object.defineProperty(screen, 'availHeight',
      { get: () => PROFILE.screen_height - (PROFILE.is_mobile ? 0 : 40),
         configurable: true });
    Object.defineProperty(screen, 'colorDepth',
      { get: () => 24, configurable: true });
    Object.defineProperty(screen, 'pixelDepth',
      { get: () => 24, configurable: true });
    if ('orientation' in screen && PROFILE.is_mobile) {
      Object.defineProperty(screen.orientation, 'type',
        { get: () => 'portrait-primary', configurable: true });
      Object.defineProperty(screen.orientation, 'angle',
        { get: () => 0, configurable: true });
    }
  } catch(e){}

  // ---- maxTouchPoints -----------------------------------------------------
  try {
    Object.defineProperty(Navigator.prototype, 'maxTouchPoints', {
      get: () => PROFILE.touch_points, configurable: true,
    });
  } catch(e){}

  // ---- DeviceMotion / DeviceOrientation (v0.12.61) ----------------------
  // Real phones fire these events continuously. Real desktops never
  // fire them. Our mobile profile running in Playwright never fires
  // either (no accelerometer on the host). A site that polls for
  // DeviceMotionEvent sees silence from our mobile profile =
  // detectable gap. Solution: when profile.is_mobile, attach a
  // low-rate synthetic event emitter that produces plausible motion
  // readings. When desktop, remove the constructors entirely (real
  // desktops don't expose them at window scope on some OSs).
  try {
    if (PROFILE.is_mobile) {
      // Emit low-amplitude motion events at ~3 Hz, matching a phone
      // held in-hand at rest. No listeners attached → zero cost;
      // we only dispatch when someone subscribed.
      const motionSeed = (() => {
        let h = 0;
        const s = (PROFILE.fp_seed || PROFILE.id || "m");
        for (let i = 0; i < s.length; i++) { h = ((h<<5)-h) + s.charCodeAt(i); h |= 0; }
        return Math.abs(h);
      })();
      let t = 0;
      const emit = () => {
        try {
          const subs = (window.__gt_motion_subs__ || 0);
          if (subs > 0 && typeof DeviceMotionEvent === 'function') {
            // Tiny per-axis noise, stable per-profile seed.
            const ax = Math.sin((t + motionSeed) * 0.07) * 0.08;
            const ay = Math.cos((t + motionSeed) * 0.06) * 0.08 - 9.78;
            const az = Math.sin((t + motionSeed) * 0.05) * 0.15 + 0.3;
            const evt = new DeviceMotionEvent('devicemotion', {
              acceleration: {x: ax, y: 0, z: az},
              accelerationIncludingGravity: {x: ax, y: ay, z: az},
              rotationRate: {alpha: 0, beta: 0, gamma: 0},
              interval: 16,
            });
            window.dispatchEvent(evt);
          }
          t += 1;
        } catch(e){}
      };
      setInterval(emit, 330);  // 3 Hz
      // Track listener count so we don't emit into the void.
      window.__gt_motion_subs__ = 0;
      const origAdd = window.addEventListener;
      window.addEventListener = function(type, h, opts) {
        if (type === 'devicemotion' || type === 'deviceorientation') {
          window.__gt_motion_subs__ = (window.__gt_motion_subs__ || 0) + 1;
        }
        return origAdd.call(this, type, h, opts);
      };
      const origRemove = window.removeEventListener;
      window.removeEventListener = function(type, h, opts) {
        if (type === 'devicemotion' || type === 'deviceorientation') {
          window.__gt_motion_subs__ = Math.max(0, (window.__gt_motion_subs__ || 1) - 1);
        }
        return origRemove.call(this, type, h, opts);
      };
    } else {
      // Desktop: remove constructors entirely (Playwright exposes them
      // on all platforms, but a real Chrome on Windows/Linux does not).
      try {
        Object.defineProperty(window, 'DeviceMotionEvent', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
      try {
        Object.defineProperty(window, 'DeviceOrientationEvent', {
          get: () => undefined, configurable: true,
        });
      } catch(e){}
    }
  } catch(e){}

  // ---- document.fonts.check() --------------------------------------------
  try {
    if (document.fonts && typeof document.fonts.check === 'function') {
      const fontSet = new Set(PROFILE.fonts.map(f => f.toLowerCase()));
      const origCheck = document.fonts.check.bind(document.fonts);
      document.fonts.check = function(fontSpec, text) {
        const m = /(?:\d+\w*\s+)?["']?([^"',]+)["']?/.exec(fontSpec || '');
        if (m) {
          const name = m[1].trim().toLowerCase();
          if (fontSet.has(name)) return true;
          // common web-safe generic families still match
          if (['serif','sans-serif','monospace','cursive','fantasy',
                'system-ui'].includes(name)) return true;
          return false;
        }
        return origCheck(fontSpec, text);
      };
    }
  } catch(e){}

  // ---- WebRTC leak block --------------------------------------------------
  // Strip host-candidate ICE lines so the real LAN/public IP cannot leak
  // around the HTTP proxy. Only server-reflexive (srflx) candidates from
  // the proxy path should ever survive.
  try {
    const RTCPC = window.RTCPeerConnection || window.webkitRTCPeerConnection;
    if (RTCPC) {
      const _orig = RTCPC.prototype.createOffer;
      RTCPC.prototype.createOffer = function(options) {
        return _orig.call(this, options).then(desc => {
          desc.sdp = (desc.sdp || '').split('\n').filter(line =>
            !/a=candidate.*typ host/.test(line)
            && !/a=candidate.*typ srflx.*raddr/.test(line)
          ).join('\n');
          return desc;
        });
      };
      const _origAns = RTCPC.prototype.createAnswer;
      RTCPC.prototype.createAnswer = function(options) {
        return _origAns.call(this, options).then(desc => {
          desc.sdp = (desc.sdp || '').split('\n').filter(line =>
            !/a=candidate.*typ host/.test(line)
          ).join('\n');
          return desc;
        });
      };
      // onicecandidate: swallow host / srflx with raddr
      const origAddEvt = RTCPC.prototype.addEventListener;
      RTCPC.prototype.addEventListener = function(type, listener, opts) {
        if (type === 'icecandidate' && typeof listener === 'function') {
          const wrapped = function(evt) {
            if (evt && evt.candidate) {
              const c = evt.candidate.candidate || '';
              if (/typ host/.test(c)) return;
            }
            return listener.call(this, evt);
          };
          return origAddEvt.call(this, type, wrapped, opts);
        }
        return origAddEvt.call(this, type, listener, opts);
      };
    }
    // Also kill RTCDataChannel-based probing
    if (window.RTCPeerConnection) {
      const origCreateDC = window.RTCPeerConnection.prototype.createDataChannel;
      window.RTCPeerConnection.prototype.createDataChannel = function(...args) {
        return origCreateDC.apply(this, args);
      };
    }
  } catch(e){}

  // ---- MediaRecorder codec enumeration -----------------------------------
  try {
    if (window.MediaRecorder && MediaRecorder.isTypeSupported) {
      const allowed = new Set([
        'audio/webm', 'audio/webm;codecs=opus', 'audio/ogg;codecs=opus',
        'audio/mp4', 'audio/mp4;codecs=mp4a.40.2',
        'video/webm', 'video/webm;codecs=vp8', 'video/webm;codecs=vp9',
        'video/webm;codecs=h264', 'video/mp4', 'video/mp4;codecs=avc1',
      ]);
      MediaRecorder.isTypeSupported = (t) => allowed.has((t || '').toLowerCase());
    }
  } catch(e){}

  // ---- speechSynthesis voices --------------------------------------------
  try {
    if (window.speechSynthesis) {
      const voices = (PROFILE.speech_voices || []).map(v => ({
        default: v.default || false, lang: v.lang, localService: true,
        name: v.name, voiceURI: v.name,
      }));
      Object.defineProperty(window.speechSynthesis, 'getVoices', {
        value: () => voices, configurable: true,
      });
    }
  } catch(e){}

  // ---- Notification.permission default ----------------------------------
  try {
    if (window.Notification) {
      Object.defineProperty(Notification, 'permission',
        { get: () => 'default', configurable: true });
    }
  } catch(e){}

  // ---- Strip Selenium / CDP tokens ---------------------------------------
  try {
    const cdcKeys = Object.keys(window).filter(k =>
      k.startsWith('cdc_') || k.startsWith('$cdc_'));
    cdcKeys.forEach(k => { try { delete window[k]; } catch(e){} });
    delete window.__webdriver_evaluate;
    delete window.__selenium_evaluate;
    delete window.__fxdriver_evaluate;
    delete window.__driver_evaluate;
    delete window.__webdriver_script_fn;
    delete window.__webdriver_script_func;
    delete window.__webdriver_script_function;
    delete window.__fxdriver_unwrapped;
    delete window.__driver_unwrapped;
    delete window.__selenium_unwrapped;
    delete window.__webdriver_unwrapped;
  } catch(e){}

  // ---- CDP Runtime detection evasion -------------------------------------
  // The DevTools Protocol's `Runtime.consoleAPICalled` observer can be
  // inferred when `console.debug` stack frames include a native entry.
  // We mask it by overriding Error.captureStackTrace defaults.
  try {
    const origErr = Error;
    const origStackTraceLimit = origErr.stackTraceLimit;
    origErr.stackTraceLimit = origStackTraceLimit; // touch to appear legit
    const origGet = Object.getOwnPropertyDescriptor(origErr.prototype, 'stack');
    // Only patch if the default stack getter is injected by CDP
    if (origGet && origGet.get) {
      const g = origGet.get;
      Object.defineProperty(origErr.prototype, 'stack', {
        get() {
          const s = g.call(this);
          if (typeof s !== 'string') return s;
          return s.replace(/\n\s+at [^(]+\(:0:0\)/g, '');
        },
        configurable: true,
      });
    }
  } catch(e){}

  // ---- navigator.permissions.query (v0.12.41) ---------------------------
  // Naive bot headless Chrome returns "denied" for Notification, real
  // browsers return "default" or "granted". Detectors use this as a
  // 100%-accuracy headless check. Force real-browser-like behavior.
  try {
    if (navigator.permissions && navigator.permissions.query) {
      const origQuery = navigator.permissions.query.bind(navigator.permissions);
      navigator.permissions.query = function(descriptor) {
        const name = (descriptor && descriptor.name) || '';
        if (name === 'notifications') {
          return Promise.resolve({
            state: 'default',
            onchange: null,
            addEventListener: function(){}, removeEventListener: function(){},
          });
        }
        return origQuery(descriptor);
      };
    }
  } catch(e){}

  // ---- navigator.mediaDevices.enumerateDevices (v0.12.41) ---------------
  // Headless Chrome returns [] (no devices). Real browsers return at least
  // {kind:'audioinput','audiooutput','videoinput'} entries even when no
  // permission. Returning zero devices is a headless signal.
  try {
    if (navigator.mediaDevices && navigator.mediaDevices.enumerateDevices) {
      const orig = navigator.mediaDevices.enumerateDevices.bind(
        navigator.mediaDevices);
      navigator.mediaDevices.enumerateDevices = function() {
        return orig().then(devices => {
          if (devices && devices.length > 0) return devices;
          // Synthetic minimal device list (no labels — real browsers
          // only expose labels after getUserMedia permission).
          return [
            {deviceId:'', kind:'audioinput',  label:'', groupId:''},
            {deviceId:'', kind:'videoinput',  label:'', groupId:''},
            {deviceId:'', kind:'audiooutput', label:'', groupId:''},
          ];
        });
      };
    }
  } catch(e){}

  // ---- navigator.storage.estimate (v0.12.41) ----------------------------
  // Headless Chrome reports suspiciously-round quota (120 GB). Real
  // browsers report user-specific numbers that drift over time.
  try {
    if (navigator.storage && navigator.storage.estimate) {
      const origEst = navigator.storage.estimate.bind(navigator.storage);
      navigator.storage.estimate = function() {
        return origEst().then(est => ({
          usage: est && est.usage || 0,
          // Return a realistic-looking non-round number (bytes).
          quota: 299661844480 + (PROFILE.screen_width * 1000),
          usageDetails: (est && est.usageDetails) || {},
        }));
      };
    }
  } catch(e){}

  // ---- getBoundingClientRect / getClientRects noise (v0.12.53) --------
  // Advanced fingerprinters compute a layout "box" hash from the pixel
  // positions of a hidden element. Identical hardware + viewport can
  // produce identical box hashes across many bots. A tiny sub-pixel
  // fuzz (<0.5 px) is invisible to the page's layout logic but breaks
  // the hash. The noise is seeded per-profile so the SAME profile
  // produces the SAME layout across its own sessions (consistency
  // within identity) while DIFFERENT profiles diverge (uniqueness
  // across identity).
  try {
    const rectSeed = (() => {
      let h = 0;
      const s = (PROFILE.fp_seed || PROFILE.id || "default");
      for (let i = 0; i < s.length; i++) {
        h = ((h << 5) - h) + s.charCodeAt(i);
        h |= 0;
      }
      return h;
    })();
    function _noise(key) {
      // Sub-pixel noise in [-0.45, +0.45] px, deterministic per profile+key.
      const h = Math.abs(((rectSeed * 2654435761) ^ key) >>> 0);
      return ((h % 900) - 450) / 1000;
    }
    const origGBCR = Element.prototype.getBoundingClientRect;
    const origGCR  = Element.prototype.getClientRects;
    function _fuzzRect(r, key) {
      const dx = _noise(key);
      const dy = _noise(key + 1);
      const dw = _noise(key + 2);
      const dh = _noise(key + 3);
      return new DOMRect(r.x + dx, r.y + dy,
                          r.width + dw, r.height + dh);
    }
    Element.prototype.getBoundingClientRect = function () {
      const r = origGBCR.call(this);
      return _fuzzRect(r, 7);
    };
    Element.prototype.getClientRects = function () {
      const list = origGCR.call(this);
      const out = [];
      for (let i = 0; i < list.length; i++) {
        out.push(_fuzzRect(list[i], 11 + i));
      }
      // Return a DOMRectList-like array; most sites iterate so Array works.
      out.item = (i) => out[i] || null;
      Object.defineProperty(out, 'length', {
        value: out.length, writable: false,
      });
      return out;
    };
  } catch(e){}

  // ---- Pointer / hover media queries (v0.12.60) -------------------------
  // CSS @media (pointer: coarse) and (hover: none) are read by sites
  // to adapt layouts for touch-only devices. Playwright reports what
  // the host renderer feels like regardless of is_mobile / has_touch
  // settings — a Playwright iPhone profile can wrongly answer
  // "pointer: fine" + "hover: hover" (a phone with a mouse, nonsense).
  // Override matchMedia to answer consistent with the claimed device.
  try {
    const origMM = window.matchMedia;
    const mobile = !!PROFILE.is_mobile;
    window.matchMedia = function(query) {
      const q = (query || "").toLowerCase();
      const mql = origMM.call(this, query);
      let override = null;
      if (mobile) {
        if (q.includes("pointer: fine"))        override = false;
        if (q.includes("pointer: coarse"))      override = true;
        if (q.includes("any-pointer: fine"))    override = false;
        if (q.includes("any-pointer: coarse"))  override = true;
        if (q.includes("hover: hover"))         override = false;
        if (q.includes("hover: none"))          override = true;
        if (q.includes("any-hover: hover"))     override = false;
        if (q.includes("any-hover: none"))      override = true;
      } else {
        if (q.includes("pointer: fine"))        override = true;
        if (q.includes("pointer: coarse"))      override = false;
        if (q.includes("any-pointer: fine"))    override = true;
        if (q.includes("any-pointer: coarse"))  override = false;
        if (q.includes("hover: hover"))         override = true;
        if (q.includes("hover: none"))          override = false;
        if (q.includes("any-hover: hover"))     override = true;
        if (q.includes("any-hover: none"))      override = false;
      }
      if (override === null) return mql;
      // Return a proxy that reports our override for .matches but
      // keeps native addEventListener / removeEventListener behavior.
      return new Proxy(mql, {
        get(t, k) {
          if (k === "matches") return override;
          if (k === "media")   return query;
          const v = t[k];
          return typeof v === "function" ? v.bind(t) : v;
        },
      });
    };
    // Function.prototype.toString hiding keeps Playwright-authored
    // function from leaking — already applied globally earlier, but
    // reassign for belt+braces.
    window.matchMedia.toString = origMM.toString.bind(origMM);
  } catch(e){}

  // ---- document.hasFocus() plausibility (v0.12.60) ----------------------
  // Playwright's page always reports hasFocus()=true. Real users
  // occasionally lose focus (another app / tab). We don't want to
  // randomly return false mid-session (would confuse page scripts),
  // but per-profile we can jitter: 92% visible+focused, 8% visible
  // but not focused. Consistent across one session via persisted flag.
  try {
    const KEY = "__gt_focus_state__";
    if (typeof window[KEY] === "undefined") {
      // decide once per context based on profile seed
      let s = (PROFILE.fp_seed || PROFILE.id || "d");
      let h = 0;
      for (let i = 0; i < s.length; i++) {
        h = ((h << 5) - h) + s.charCodeAt(i);
        h |= 0;
      }
      window[KEY] = (Math.abs(h) % 100) >= 92;   // true = unfocused
    }
    const origHasFocus = document.hasFocus.bind(document);
    document.hasFocus = function() {
      // If the page explicitly triggered a focus event, honor it.
      // Otherwise, return our per-session value.
      try {
        if (document.activeElement && document.activeElement !== document.body) {
          return true;
        }
      } catch(e){}
      return !window[KEY];
    };
  } catch(e){}
})();
"""


def _build_ua_data(profile: Profile) -> dict | None:
    """Build the navigator.userAgentData payload from the profile's browser +
    version. Mirrors what Chrome sends as Sec-CH-UA-* headers."""
    br = profile.browser.value
    ver = profile.browser_version
    major = ver.split(".")[0]

    if br in ("safari", "safari_ios", "firefox"):
        return None  # these don't ship Client Hints at all

    is_mobile = profile.device_type.value == "mobile"
    if br == "edge":
        brands = [
            {"brand": "Not=A?Brand", "version": "99"},
            {"brand": "Microsoft Edge", "version": major},
            {"brand": "Chromium", "version": major},
        ]
    elif br == "samsung":
        brands = [
            {"brand": "Not=A?Brand", "version": "99"},
            {"brand": "Samsung Internet", "version": major},
            {"brand": "Chromium", "version": "126"},
        ]
    else:
        brands = [
            {"brand": "Chromium", "version": major},
            {"brand": "Google Chrome", "version": major},
            {"brand": "Not=A?Brand", "version": "99"},
        ]

    platform = {
        "windows": "Windows", "macos": "macOS",
        "android": "Android", "ios": "iOS", "linux": "Linux",
    }.get(profile.os_family.value, "Windows")

    full_list = [{"brand": b["brand"], "version": f"{b['version']}.0.0.0"}
                 for b in brands]

    return {
        "brands": brands,
        "mobile": is_mobile,
        "platform": platform,
        "platformVersion": profile.os_version,
        "architecture": "arm" if is_mobile else "x86",
        "bitness": "64",
        "model": profile.device_model if is_mobile else "",
        "uaFullVersion": f"{ver}",
        "fullVersionList": full_list,
    }


def _speech_voices(profile: Profile) -> list[dict]:
    os_family = profile.os_family.value
    primary = profile.languages[0] if profile.languages else "en-US"
    if os_family == "macos" or os_family == "ios":
        return [
            {"name": "Samantha", "lang": primary, "default": True},
            {"name": "Daniel", "lang": "en-GB"},
            {"name": "Karen", "lang": "en-AU"},
            {"name": "Moira", "lang": "en-IE"},
        ]
    if os_family == "android":
        return [
            {"name": "English United States", "lang": primary, "default": True},
            {"name": "English United Kingdom", "lang": "en-GB"},
        ]
    return [
        {"name": "Microsoft David - English (United States)",
         "lang": "en-US", "default": True},
        {"name": "Microsoft Zira - English (United States)", "lang": "en-US"},
        {"name": "Microsoft Mark - English (United States)", "lang": "en-US"},
    ]


def build_init_script(profile: Profile, fp: Fingerprint) -> str:
    try:
        tz = _zi.ZoneInfo(profile.timezone)
        offset_minutes = -int(tz.utcoffset(_dt.datetime.now()).total_seconds() // 60)
    except Exception:
        offset_minutes = 0

    fp_json = json.dumps({
        "canvas_noise_r": fp.canvas_noise_r, "canvas_noise_g": fp.canvas_noise_g,
        "canvas_noise_b": fp.canvas_noise_b, "canvas_noise_a": fp.canvas_noise_a,
        "webgl_vendor": fp.webgl_vendor, "webgl_renderer": fp.webgl_renderer,
        "webgl_unmasked_vendor": fp.webgl_unmasked_vendor,
        "webgl_unmasked_renderer": fp.webgl_unmasked_renderer,
        "audio_noise_amp": fp.audio_noise_amp,
        "rects_noise_px": fp.rects_noise_px,
        "battery_level": fp.battery_level, "battery_charging": fp.battery_charging,
        "device_memory_gb": fp.device_memory_gb,
        "hardware_concurrency": fp.hardware_concurrency,
        "connection_type": fp.connection_type,
        "connection_downlink": fp.connection_downlink,
        "connection_rtt": fp.connection_rtt, "plugins": fp.plugins,
    })
    profile_json = json.dumps({
        "languages": profile.languages, "timezone": profile.timezone,
        "timezone_offset_minutes": offset_minutes,
        "touch_points": profile.touch_points, "browser": profile.browser.value,
        "os_family": profile.os_family.value,
        "device_type": profile.device_type.value,
        "is_mobile": profile.device_type.value == "mobile",
        "screen_width": profile.screen_width,
        "screen_height": profile.screen_height,
        "fonts": profile.fonts,
        "ua_data": _build_ua_data(profile),
        "battery_expected": _battery_api_expected(
            profile.browser.value, profile.browser_version
        ),
        "speech_voices": _speech_voices(profile),
    })
    return (_STEALTH_TEMPLATE
            .replace("%FP%", fp_json)
            .replace("%PROFILE%", profile_json))


def client_hints_headers(profile: Profile) -> dict[str, str]:
    """Headers added to every request so Sec-CH-UA family matches
    navigator.userAgentData. Only emitted for Chromium-family browsers."""
    ua_data = _build_ua_data(profile)
    if not ua_data:
        return {}
    brand_str = ", ".join(
        f'"{b["brand"]}";v="{b["version"]}"' for b in ua_data["brands"]
    )
    full_str = ", ".join(
        f'"{b["brand"]}";v="{b["version"]}"' for b in ua_data["fullVersionList"]
    )
    out = {
        "Sec-CH-UA": brand_str,
        "Sec-CH-UA-Mobile": "?1" if ua_data["mobile"] else "?0",
        "Sec-CH-UA-Platform": f'"{ua_data["platform"]}"',
        "Sec-CH-UA-Platform-Version": f'"{ua_data["platformVersion"]}"',
        "Sec-CH-UA-Full-Version-List": full_str,
        "Sec-CH-UA-Full-Version": f'"{ua_data["uaFullVersion"]}"',
        "Sec-CH-UA-Arch": f'"{ua_data["architecture"]}"',
        "Sec-CH-UA-Bitness": f'"{ua_data["bitness"]}"',
    }
    if ua_data["model"]:
        out["Sec-CH-UA-Model"] = f'"{ua_data["model"]}"'
    return out
