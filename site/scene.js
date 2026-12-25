// The 3D things on the page, drawn in a worker. Everything is built here from simple shapes; no models are downloaded.
// stage.js tells it what is seen, touched and said.
import * as THREE from "three"

const YELLOW = 0xffd33d
const INK = 0x17150a
let still = false

/* ---------- shapes ---------- */
const clay = (color, more) => new THREE.MeshPhysicalMaterial({ color, roughness: 0.38, clearcoat: 0.7, clearcoatRoughness: 0.25, ...more })
const mesh = (geometry, material, x = 0, y = 0, z = 0) => {
  const m = new THREE.Mesh(geometry, material)
  m.position.set(x, y, z)
  return m
}
const group = (...parts) => new THREE.Group().add(...parts)

function rounded(w, h, r) {
  const s = new THREE.Shape()
  const [x, y] = [w / 2, h / 2]
  s.moveTo(-x + r, -y)
    .lineTo(x - r, -y)
    .quadraticCurveTo(x, -y, x, -y + r)
  s.lineTo(x, y - r).quadraticCurveTo(x, y, x - r, y)
  s.lineTo(-x + r, y).quadraticCurveTo(-x, y, -x, y - r)
  s.lineTo(-x, -y + r).quadraticCurveTo(-x, -y, -x + r, -y)
  return s
}
function thick(shape, depth, bevel = 0.08) {
  const g = new THREE.ExtrudeGeometry(shape, { depth, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 6, curveSegments: 20 })
  return g.translate(0, 0, -depth / 2)
}

/** A soft patch that follows the round head (radius 1), so no part of it sinks in. `edge` gives its outline by angle. */
function patch(edge, x, y, lift, color) {
  const [around, rings] = [72, 14]
  const spots = []
  const faces = []
  for (let r = 0; r <= rings; r++)
    for (let a = 0; a <= around; a++) {
      const angle = (a / around) * Math.PI * 2
      const far = edge(angle)
      const k = r / rings
      const [px, py] = [x + Math.cos(angle) * far * k, y + Math.sin(angle) * far * k]
      const rim = Math.min(1, ((1 - k) * far) / 0.07)
      const out = 0.99 + lift * Math.sqrt(1 - (1 - rim) ** 2)
      spots.push(px * out, py * out, Math.sqrt(1 - px * px - py * py) * out)
      const n = r * (around + 1) + a
      if (r < rings && a < around) faces.push(n, n + around + 1, n + 1, n + 1, n + around + 1, n + around + 2)
    }
  const g = new THREE.BufferGeometry()
  g.setAttribute("position", new THREE.Float32BufferAttribute(spots, 3))
  g.setIndex(faces)
  g.computeVertexNormals()
  return mesh(g, clay(color, { side: THREE.DoubleSide }))
}
const oval = (w, h) => (a) => (w * h) / Math.hypot(h * Math.cos(a), w * Math.sin(a))
/** The outline of a laughing mouth: flat above, a half circle below. Seen from a point `down` under the flat side. */
const grin = (radius, down) => (a) => {
  const up = Math.sin(a)
  const circle = down * up + Math.sqrt(radius ** 2 - (down * Math.cos(a)) ** 2)
  return up > 0 ? Math.min(circle, down / up) : circle
}
const laughing = (radius, y) =>
  group(patch(grin(radius, radius * 0.4), 0, y - radius * 0.4, 0.05, INK), patch(oval(radius * 0.52, radius * 0.28), 0, y - radius * 0.66, 0.085, 0xff6b5e))

function badge() {
  const play = new THREE.Shape()
  play.moveTo(-0.06, 0.42).lineTo(0.56, 0).lineTo(-0.06, -0.42).closePath()
  const line = (w, x, y) => mesh(new THREE.CapsuleGeometry(0.085, w, 6, 14).rotateZ(Math.PI / 2), clay(INK), x, y, 0.36)
  const lines = [line(0.12, -0.45, 0.32), line(0.3, -0.53, 0), line(0.12, -0.45, -0.32)]
  const all = group(
    mesh(thick(rounded(1.8, 1.8, 0.5), 0.36, 0.14), clay(YELLOW)),
    mesh(thick(play, 0.1, 0.09), clay(INK), 0, 0, 0.32),
    ...lines,
  )
  all.userData.live = (t) => lines.forEach((l, i) => (l.scale.x = 1 + 0.35 * Math.sin(t * 7 + i * 1.7)))
  return all
}

function bubble(color = 0xf4f3ee, ink = INK) {
  const s = rounded(1.7, 1.15, 0.45)
  const tail = new THREE.Shape()
  tail.moveTo(-0.5, -0.4).lineTo(-0.62, -0.9).lineTo(0, -0.5).closePath()
  const dots = [-0.42, 0, 0.42].map((x) => mesh(new THREE.SphereGeometry(0.12, 24, 16), clay(ink), x, 0, 0.26))
  const all = group(mesh(thick(s, 0.2, 0.12), clay(color)), mesh(thick(tail, 0.12, 0.08), clay(color)), ...dots)
  all.userData.live = (t) => dots.forEach((d, i) => (d.position.y = 0.1 * Math.max(0, Math.sin(t * 5 - i * 0.7))))
  return all
}

function laugh() {
  const dark = clay(INK)
  const eye = (x) => {
    const e = mesh(new THREE.TorusGeometry(0.2, 0.055, 12, 24, Math.PI), dark, x, 0.2, 0.86)
    e.rotation.set(-0.2, x * 0.9, 0)
    return e
  }
  const mouth = laughing(0.52, -0.06)
  const tear = (x) => {
    const d = mesh(new THREE.SphereGeometry(0.17, 24, 16).scale(0.85, 1.25, 0.8), clay(0x6cc4ff, { roughness: 0.1 }), x, 0.02, 0.72)
    d.rotation.z = x * 0.7
    return d
  }
  const tears = [tear(-0.76), tear(0.76)]
  const all = group(mesh(new THREE.SphereGeometry(1, 48, 32), clay(YELLOW)), eye(-0.36), eye(0.36), mouth, ...tears)
  all.userData.live = (t) => {
    mouth.scale.y = 1.06 + 0.06 * Math.sin(t * 11)
    all.rotation.z += 0.05 * Math.sin(t * 5.5)
    tears.forEach((d, i) => d.scale.setScalar(1 + 0.18 * Math.sin(t * 5 + i * 2)))
  }
  return all
}

/** What the streamer says and feels: how loud, and which of the MOODS. */
const talk = { loud: 0, mood: "bored" }

// what each mood does: skin, how open the eyes are, brows (height, tilt), how the head hangs, how much it hops
const MOODS = {
  bored: { skin: 0xb9b08a, eyes: 0.22, brow: [0.47, -0.22], hang: 0.2, hop: 0 },
  better: { skin: 0xf0c84a, eyes: 0.9, brow: [0.62, 0], hang: 0, hop: 0.02 },
  happy: { skin: YELLOW, eyes: 1, brow: [0.72, -0.1], hang: -0.08, hop: 0.16 },
  hurt: { skin: 0x7ea6f0, eyes: 0.8, brow: [0.6, 0.5], hang: 0.14, hop: 0 },
  shock: { skin: 0xff9d5c, eyes: 1.5, brow: [0.86, 0], hang: -0.1, hop: 0 },
}

function streamer() {
  const dark = clay(INK)
  const white = clay(0xf4f3ee)
  const skin = clay(YELLOW)
  const sides = [-1, 1]
  const eyes = sides.map((x) => {
    const e = group(
      mesh(new THREE.SphereGeometry(0.18, 24, 16).scale(0.8, 1.1, 0.5), dark),
      mesh(new THREE.SphereGeometry(0.055, 16, 12), white, 0.04, 0.07, 0.08),
    )
    e.position.set(x * 0.34, 0.2, 0.91)
    return e
  })
  const arcs = sides.map((x) => mesh(new THREE.TorusGeometry(0.18, 0.055, 12, 24, Math.PI), dark, x * 0.35, 0.14, 0.93))
  const brows = sides.map((x) => mesh(new THREE.CapsuleGeometry(0.05, 0.24, 6, 14).rotateZ(Math.PI / 2), dark, x * 0.36, 0.6, 0.8))
  const cheeks = sides.map((x) => patch(oval(0.15, 0.1), x * 0.6, -0.14, 0.03, 0xff8f6b))
  const bend = (turn) => {
    const y = turn ? -0.26 : -0.52
    const m = mesh(new THREE.TorusGeometry(0.25, 0.055, 12, 28, Math.PI), dark, 0, y, Math.sqrt(1 - y * y) + 0.01)
    m.rotation.set(0.42, 0, turn) // leans with the chin, so the middle does not sink in
    return m
  }
  const mouths = {
    bored: mesh(new THREE.CapsuleGeometry(0.05, 0.34, 6, 14).rotateZ(Math.PI / 2), dark, 0, -0.36, 0.93),
    better: bend(Math.PI),
    happy: laughing(0.46, -0.1),
    hurt: bend(0),
  }
  const open = group(
    mesh(new THREE.SphereGeometry(0.3, 32, 24).scale(1, 1, 0.35), dark),
    mesh(new THREE.SphereGeometry(0.17, 24, 16).scale(1, 0.7, 0.5), clay(0xff6b5e), 0, -0.13, 0.07),
  )
  open.position.set(0, -0.34, 0.9)
  const tears = sides.map((x) =>
    mesh(new THREE.SphereGeometry(0.11, 24, 16).scale(0.85, 1.25, 0.8), clay(0xffffff, { roughness: 0.1 }), x * 0.42, 0, 0.9),
  )
  const z = new THREE.Shape()
  z.moveTo(-0.5, 0.5).lineTo(0.5, 0.5).lineTo(0.5, 0.25).lineTo(-0.1, -0.25).lineTo(0.5, -0.25).lineTo(0.5, -0.5)
  z.lineTo(-0.5, -0.5).lineTo(-0.5, -0.25).lineTo(0.1, 0.25).lineTo(-0.5, 0.25).closePath()
  const snores = [0, 1, 2].map(() => mesh(thick(z, 0.12, 0.05), white))
  const band = mesh(new THREE.TorusGeometry(1.1, 0.09, 16, 48, Math.PI), white)
  const ears = sides.map((x) => mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.26, 40).rotateZ(Math.PI / 2), white, x * 1.06, 0))
  const head = mesh(new THREE.SphereGeometry(1, 48, 32), skin)
  const all = group(head, ...eyes, ...arcs, ...brows, ...cheeks, ...Object.values(mouths), open, ...tears, ...snores, band, ...ears)

  const tint = new THREE.Color()
  const now = { eyes: 1, high: 0.6, tilt: 0, hang: 0, hop: 0, loud: 0 }
  const follow = (name, aim, pace = 0.16) => (now[name] += (aim - now[name]) * (still ? 1 : pace))
  all.userData.live = (t) => {
    const { mood } = talk
    const shock = mood === "shock"
    const want = MOODS[mood]
    skin.color.lerp(tint.set(want.skin), still ? 1 : 0.12)
    follow("eyes", want.eyes, 0.25)
    follow("high", want.brow[0], 0.25)
    follow("tilt", want.brow[1])
    follow("hang", want.hang, 0.08)
    follow("hop", want.hop)
    follow("loud", talk.loud * (0.75 + 0.25 * Math.sin(t * 24)), 0.35)

    const happy = mood === "happy"
    const blink = t % 3.4 < 0.12 ? 0.1 : 1
    eyes.forEach((e) => ((e.visible = !happy), e.scale.set(Math.max(1, now.eyes), now.eyes * blink, 1)))
    arcs.forEach((e) => (e.visible = happy))
    cheeks.forEach((e) => (e.visible = happy || mood === "better"))
    brows.forEach((b, i) => ((b.position.y = now.high), (b.rotation.z = -sides[i] * now.tilt)))
    // a word opens the mouth; between words it shows the mood
    const wide = shock ? 0.85 : mood === "bored" ? now.loud * 0.45 : now.loud
    const says = shock || (!happy && wide > 0.12)
    open.visible = says
    open.scale.set(0.8 + 0.35 * wide, 0.14 + 1.05 * wide, 1)
    for (const [name, m] of Object.entries(mouths)) m.visible = !says && name === mood
    mouths.happy.scale.y = 1 + 0.18 * now.loud
    tears.forEach((d, i) => {
      const k = (t * 0.8 + i * 0.5) % 1
      d.visible = mood === "hurt"
      d.position.set(sides[i] * (0.42 + 0.06 * k), 0.05 - 0.75 * k, 0.94 - 0.28 * k * k)
      d.scale.setScalar(Math.sin(Math.min(1, k * 1.15) * Math.PI) ** 0.5 || 0.001)
    })
    snores.forEach((s, i) => {
      const k = (t * 0.3 + i / 3) % 1
      s.visible = mood === "bored"
      s.position.set(0.75 + 0.55 * k + 0.08 * Math.sin(k * 9), 0.75 + 0.75 * k, 0.5)
      s.scale.setScalar((0.16 + 0.24 * k) * Math.min(1, (1 - k) * 5))
      s.rotation.z = 0.25 * Math.sin(k * 6)
    })
    all.position.y += 0.05 * now.loud + now.hop * Math.abs(Math.sin(t * 5)) - now.hang * 0.3
    all.rotation.x += now.hang
    all.rotation.z += 0.12 * Math.sin(t * 5) * (happy ? 1 : now.loud) + (mood === "bored" ? 0.12 : 0)
  }
  return all
}

function heart() {
  const s = new THREE.Shape()
  s.moveTo(0, -0.75).bezierCurveTo(-1.35, 0.1, -0.75, 1.05, 0, 0.42).bezierCurveTo(0.75, 1.05, 1.35, 0.1, 0, -0.75)
  const all = group(mesh(thick(s, 0.2, 0.2), clay(0xff5d52)))
  all.userData.live = (t) => all.children[0].scale.setScalar(1 + 0.09 * Math.max(0, Math.sin(t * 6)) ** 4)
  return all
}

function bolt() {
  const s = new THREE.Shape()
  s.moveTo(0.18, 0.95).lineTo(-0.5, -0.12).lineTo(-0.04, -0.12).lineTo(-0.18, -0.95).lineTo(0.5, 0.16).lineTo(0.04, 0.16).closePath()
  return group(mesh(thick(s, 0.16, 0.09), clay(YELLOW)))
}

function cup() {
  const side = [
    [0, -0.85],
    [0.6, -0.85],
    [0.7, -0.75],
    [0.88, 0.8],
    [0.84, 0.86],
    [0.78, 0.8],
    [0.7, 0.4],
    [0, 0.4],
  ].map(([x, y]) => new THREE.Vector2(x, y))
  const white = clay(0xf4f3ee, { side: THREE.DoubleSide })
  const handle = mesh(new THREE.TorusGeometry(0.42, 0.11, 16, 40), white, 0.95, 0, 0)
  const steam = [0, 1, 2].map((i) =>
    mesh(new THREE.SphereGeometry(0.16, 24, 16), clay(0xffffff, { transparent: true }), (i - 1) * 0.36, 1, 0),
  )
  const all = group(
    mesh(new THREE.LatheGeometry(side, 56), white),
    handle,
    mesh(new THREE.CylinderGeometry(0.8, 0.8, 0.04, 48), clay(0x4a2c1a, { roughness: 0.15 }), 0, 0.6, 0),
    ...steam,
  )
  all.userData.live = (t) =>
    steam.forEach((s, i) => {
      const k = (t * 0.35 + i / 3) % 1
      s.position.y = 0.85 + k * 1.3
      s.position.x = (i - 1) * 0.36 + 0.12 * Math.sin(k * 7 + i)
      s.scale.setScalar(0.4 + k)
      s.material.opacity = 0.75 * Math.sin(k * Math.PI)
    })
  return all
}

function lock() {
  const steel = clay(0xe9e8e2, { metalness: 0.35, roughness: 0.25 })
  const bow = group(
    mesh(new THREE.TorusGeometry(0.48, 0.13, 18, 40, Math.PI), steel, 0, 0.45),
    mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.6, 24), steel, -0.48, 0.16),
    mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.6, 24), steel, 0.48, 0.16),
  )
  bow.position.y = 0.35
  const key = group(
    mesh(new THREE.SphereGeometry(0.17, 24, 16).scale(1, 1, 0.5), clay(INK), 0, 0.06),
    mesh(new THREE.CapsuleGeometry(0.075, 0.28, 6, 14), clay(INK), 0, -0.16),
  )
  key.position.set(0, -0.35, 0.42)
  const all = group(mesh(thick(rounded(1.6, 1.25, 0.34), 0.5, 0.14), clay(YELLOW), 0, -0.38), bow, key)
  // opens a little, then clicks shut again
  all.userData.live = (t) => (bow.position.y = 0.35 + 0.22 * Math.max(0, Math.sin(t * 1.6)) ** 6)
  return all
}

/* ---------- the phone: a clip with captions, drawn on a canvas ---------- */
const LINES = {
  en: [
    "WAIT|FOR|IT",
    "NO|WAY",
    "CLIP|THAT!",
    "WHAT|WAS|THAT",
    "HE|DID|IT",
    "RUN!|RUN!",
    "OH|NO",
    "LET'S|GO!",
    "ONE|MORE|TIME",
    "WHO|IS|THIS",
    "I|CAN'T",
    "TOO|EASY",
    "PLOT|TWIST",
    "SAY|WHAT?",
  ],
  tr: [
    "DUR|DUR",
    "YOK|ARTIK",
    "BUNU|KES!",
    "NE|OLDU|YA",
    "KAÇ!|KAÇ!",
    "ŞAKA|MI|BU",
    "BEN|BİTTİM",
    "BİR|DAHA!",
    "KİM|BU|ADAM",
    "İNANMAM",
    "ÇOK|KOLAY",
    "HADİ|HADİ",
    "O NE|ÖYLE",
    "GELDİ|İŞTE",
  ],
}
const BEAT = 2.1 // seconds a line stays
const WORD = 0.42 // seconds
const phoneState = { look: "pop", language: "en" }

function phone() {
  const W = 540
  const H = 1110
  const canvas = new OffscreenCanvas(W, H)
  const c = canvas.getContext("2d")
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.anisotropy = 8

  let left = []
  let shown = -1
  let text
  function captions(t) {
    // another line by chance with every beat, from a round without repeats
    const all = LINES[phoneState.language]
    const turn = Math.floor(t / BEAT)
    if (turn !== shown || !all.includes(text)) {
      if (!left.length || !all.includes(left[0])) left = [...all].sort(() => Math.random() - 0.5)
      shown = turn
      text = left.pop()
    }
    const line = text.split("|")
    const at = t % BEAT
    const now = Math.min(line.length - 1, Math.floor(at / WORD))
    const { look } = phoneState
    c.textAlign = "center"
    c.textBaseline = "middle"
    c.lineJoin = "round"
    line.forEach((word, i) => {
      if (at < i * WORD && look === "pop") return
      const age = at - i * WORD
      const y = 560 + (i - (line.length - 1) / 2) * 138
      const on = look === "fill" ? i <= now : i === now
      c.save()
      c.translate(W / 2, y)
      c.font = "900 128px Caption, sans-serif"
      const width = c.measureText(word).width
      const pop = look === "pop" && age >= 0 ? 1 + 0.5 * Math.max(0, 1 - age / 0.16) ** 2 : 1
      const size = Math.min(pop, (W - 90) / width) // a long word never leaves the screen
      c.scale(size, size)
      if (look === "box" && on) {
        c.fillStyle = "#ffd33d"
        c.beginPath()
        c.roundRect(-width / 2 - 22, -66, width + 44, 128, 24)
        c.fill()
        c.fillStyle = "#17150a"
      } else {
        if (look === "neon") {
          c.shadowColor = on ? "#ffd33d" : "#000"
          c.shadowBlur = on ? 46 : 12
        } else {
          c.strokeStyle = "#000"
          c.lineWidth = 24
          c.strokeText(word, 0, 0)
        }
        c.fillStyle = on && look !== "plain" ? "#ffd33d" : "#fff"
      }
      c.fillText(word, 0, 0)
      c.restore()
    })
  }

  function draw(t) {
    c.clearRect(0, 0, W, H)
    c.save()
    c.beginPath()
    c.roundRect(0, 0, W, H, 74)
    c.clip()
    c.fillStyle = "#2b2b2b"
    c.fillRect(0, 0, W, H)
    // the chat runs through the bottom as a graph, and jumps with every new line of words
    const jump = 1 + 0.5 * Math.max(0, 1 - (t % BEAT) / 0.5)
    for (let i = 0; i < 12; i++) {
      const h = (90 + 150 * Math.abs(Math.sin(i * 1.3 + t * 1.7) * Math.cos(i * 0.6 - t))) * jump
      c.fillStyle = i % 5 === 2 ? "#ffd33d" : "#4a4a4a"
      c.beginPath()
      c.roundRect(24 + i * 42, H - h - 40, 28, h, 14)
      c.fill()
    }
    // like a video in a feed: who, and how far
    c.fillStyle = "#4a4a4a"
    c.beginPath()
    c.arc(76, 96, 32, 0, 7)
    c.fill()
    c.beginPath()
    c.roundRect(126, 82, 190, 28, 14)
    c.fill()
    captions(t)
    c.fillStyle = "#ffd33d"
    c.fillRect(0, H - 10, (W * (t % 6.3)) / 6.3, 10)
    c.restore()
    texture.needsUpdate = true
  }

  const body = mesh(thick(rounded(2.6, 5.2, 0.42), 0.16, 0.11), clay(0x101010, { roughness: 0.25 }))
  const screen = mesh(
    new THREE.PlaneGeometry(2.56, 5.2),
    new THREE.MeshBasicMaterial({ map: texture, transparent: true, toneMapped: false }),
    0,
    0,
    0.196,
  )
  const all = group(body, screen)
  all.userData.live = draw
  return all
}

/* ---------- scenes: what is where ---------- */
// The canvas is larger than its place on the page by this much (style.css: --bleed), so a thing that jumps is not cut.
const BLEED = 1.6
// place, size, turn, and how far it floats
const SCENES = {
  hero: {
    height: 7.1,
    width: 6.7,
    things: () => [
      [phone(), [0, 0, 0], 1, [0, -0.28, 0.02], 0.08],
      [badge(), [-1.95, 1.95, 0.9], 0.78, [0.1, 0.45, 0.16], 0.16],
      [laugh(), [1.85, 1.1, 1], 0.86, [0, -0.3, -0.12], 0.2],
      [bubble(), [1.75, 2.75, -0.3], 0.62, [0, -0.3, 0.1], 0.14],
      [heart(), [-1.9, -0.65, 0.7], 0.6, [0, 0.4, 0.2], 0.18],
      [bubble(YELLOW), [-1.75, -2.35, 0.8], 0.66, [0, 0.35, -0.08], 0.14],
      [bolt(), [1.85, -1.6, 0.8], 0.8, [0, -0.45, -0.2], 0.16],
    ],
  },
  talk: { height: 2.9, things: () => [[streamer(), [0, -0.05, 0], 1, [0.06, -0.25, 0], 0.03]] },
  cup: { height: 3.2, things: () => [[cup(), [-0.15, -0.45, 0], 1, [0.32, -0.45, 0], 0.05]] },
  lock: { height: 2.7, things: () => [[lock(), [0, -0.1, 0], 1, [0.1, -0.5, 0.08], 0.08]] },
  end: {
    height: 2.8,
    things: () => [
      [badge(), [0, 0, 0], 1.05, [0.1, -0.4, 0.08], 0.1],
      [laugh(), [1.45, 0.75, -0.7], 0.45, [0, -0.3, -0.2], 0.16],
      [bubble(), [-1.45, 0.8, -0.6], 0.5, [0, 0.35, 0.12], 0.14],
      [heart(), [-1.35, -0.85, 0.2], 0.36, [0, 0.4, 0.2], 0.14],
    ],
  },
}

let renderer
let light // the reflections, shared by all scenes
function begin() {
  renderer = new THREE.WebGLRenderer({ canvas: new OffscreenCanvas(1, 1), antialias: true, alpha: true })
  renderer.toneMapping = THREE.NeutralToneMapping
  renderer.toneMappingExposure = 1.1
  const room = new THREE.Scene()
  const lamp = (power, size, ...at) => {
    const m = mesh(
      new THREE.PlaneGeometry(size, size),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(power, power, power), side: THREE.DoubleSide }),
      ...at,
    )
    m.lookAt(0, 0, 0)
    room.add(m)
  }
  room.background = new THREE.Color(0.2, 0.2, 0.21)
  lamp(7, 4, 0, 7, 4)
  lamp(3, 3, -7, 1, 4)
  lamp(2.5, 3, 7, 0, 2)
  light = new THREE.PMREMGenerator(renderer).fromScene(room, 0.04).texture
}

const shown = new Set()
let paused = false
let clock = 0
let last = 0

function scene({ id, name, canvas, size }) {
  const { height, width = height, things } = SCENES[name]
  const world = new THREE.Scene()
  world.environment = light
  const sun = new THREE.DirectionalLight(0xffffff, 2.2)
  sun.position.set(-3, 6, 7)
  world.add(sun)
  const wider = 2 * Math.atan(BLEED * Math.tan((13 * Math.PI) / 180))
  const camera = new THREE.PerspectiveCamera((wider * 180) / Math.PI, 1, 1, 60)
  const far = height / 2 / Math.tan((13 * Math.PI) / 180)
  const stage = new THREE.Group()
  world.add(stage)
  const parts = things().map(([thing, at, size, turn, float], i) => {
    thing.position.set(...at)
    thing.scale.setScalar(size)
    thing.rotation.set(...turn)
    stage.add(thing)
    return { thing, at, size, turn, float, i, hit: -9 }
  })
  const s = {
    id,
    canvas,
    pixels: size,
    c: canvas.getContext("2d"),
    world,
    camera,
    stage,
    parts,
    far,
    wide: width / height,
    look: [0, 0],
    aim: [0, 0],
    born: null,
  }

  const pointer = new THREE.Vector2()
  const ray = new THREE.Raycaster()
  s.poke = (at) => {
    pointer.set(...at)
    if (Math.abs(pointer.x) > 1 || Math.abs(pointer.y) > 1) return
    ray.setFromCamera(pointer, camera)
    const [found] = ray.intersectObjects(parts.map((p) => p.thing))
    const p = found && parts.find((p) => p.thing.getObjectById(found.object.id))
    if (p && clock - p.hit > 0.7) p.hit = clock
  }
  return s
}

function paint(s) {
  const [width, height] = s.pixels
  if (!width || !height) return
  if (s.canvas.width !== width || s.canvas.height !== height) Object.assign(s.canvas, { width, height })
  s.born ??= clock
  const age = still ? 9 : clock - s.born
  s.look = s.look.map((v, i) => v + (s.aim[i] - v) * 0.07)
  // a narrow canvas first pulls things together, then steps back
  const fit = Math.min(1, width / height / s.wide)
  const spread = Math.max(0.78, fit)
  s.camera.position.z = (s.far * spread) / fit
  s.stage.rotation.set(s.look[1] * 0.16, s.look[0] * 0.3, 0)
  for (const { thing, at, size, turn, float, i, hit } of s.parts) {
    // arrives with a small overshoot, one after the other
    const k = Math.min(1, Math.max(0, (age - i * 0.09) / 0.8))
    const come = 1 + 2.4 * (k - 1) ** 3 + 1.4 * (k - 1) ** 2
    // a touch squashes it, throws it round once and lets it settle
    const h = clock - hit
    const spin = h < 1 ? 1 - (1 - h) ** 3 : 1
    const spring = h < 1.2 ? Math.exp(-h * 4) * Math.sin(h * 16) * 0.22 : 0
    thing.scale.set(size * come * (1 - spring), size * come * (1 + spring), size * come)
    thing.position.set(at[0] * spread, at[1] + float * Math.sin(clock * 1.3 + i * 1.9), at[2])
    thing.rotation.set(
      turn[0],
      turn[1] + 0.12 * Math.sin(clock * 0.9 + i) + (i || s.parts.length === 1 ? spin * Math.PI * 2 : 0),
      turn[2] + 0.06 * Math.sin(clock * 1.1 + i * 2),
    )
    thing.userData.live?.(clock)
  }
  s.camera.aspect = width / height
  s.camera.updateProjectionMatrix()
  renderer.setSize(width, height, false)
  renderer.render(s.world, s.camera)
  s.c.clearRect(0, 0, width, height)
  s.c.drawImage(renderer.domElement, 0, 0)
  if (!s.drawn) postMessage({ ready: s.id })
  s.drawn = true
}

function tick(now) {
  clock += Math.min(0.05, Math.max(0, now - last) / 1000) // the first frame can be older than "last"
  last = now
  for (const s of shown) paint(s)
  if (!paused && shown.size) requestAnimationFrame(tick)
  else last = 0
}
const run = () => {
  if (last || paused || !shown.size) return
  last = performance.now()
  requestAnimationFrame(tick)
}
/** Something changed while nothing moves: draw it once. */
const repaint = () => paused && shown.forEach(paint)

const waiting = new Map() // canvases whose scene is built when they come near
const scenes = new Map()
let begun

const orders = {
  begin(what) {
    still = paused = what.still
    phoneState.language = what.language
    if (still) clock = 3.4 // a moment with words on the phone
    begin()
    const font = new FontFace("Caption", "url(/fonts/montserrat-black.woff2)")
    self.fonts.add(font)
    begun = font.load().catch(() => {}) // without it the words are plain
    postMessage({})
  },
  add(what) {
    waiting.set(what.id, what)
  },
  async visible({ id, yes }) {
    await begun
    if (yes && waiting.has(id)) {
      scenes.set(id, scene(waiting.get(id)))
      waiting.delete(id)
    }
    const s = scenes.get(id)
    if (!s) return
    if (yes) shown.add(s)
    else shown.delete(s)
    repaint()
    run()
  },
  size({ id, size }) {
    const s = scenes.get(id)
    if (s) s.pixels = size
    else if (waiting.has(id)) waiting.get(id).size = size
    repaint()
  },
  point({ id, at, aim }) {
    const s = scenes.get(id)
    if (!s) return
    s.poke(at)
    if (aim) s.aim = aim
  },
  tell(what) {
    if ("loud" in what) talk.loud = what.loud
    if ("mood" in what) talk.mood = what.mood
    if ("look" in what) phoneState.look = what.look
    if ("paused" in what) paused = what.paused
    repaint()
    run()
  },
}
onmessage = async ({ data }) => {
  try {
    for (const [order, what] of Object.entries(data)) await orders[order](what)
  } catch (e) {
    postMessage({ failed: String(e) }) // no WebGL here
  }
}
