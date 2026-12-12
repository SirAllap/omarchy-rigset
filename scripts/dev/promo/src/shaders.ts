const SQ = "float PW(float a, float b){ return pow(abs(a), b); }\n";
export const cloudVS = SQ + /* glsl */ `
attribute vec4 aA, aB, aS; attribute vec3 cA, cB;
uniform mat4 uMA, uMB; uniform float uM, uScatter, uTime, uPx, uSweep, uFocus, uCoc, uOwnA, uOwnB, uSwirl, uPulse, uGa, uGb;
uniform vec3 uAccent; varying vec3 vC; varying float vA;
vec3 flow(vec3 p, float t){ return vec3(sin(p.y*1.7+t)+cos(p.z*1.3-t*.7), sin(p.z*1.5+t*.8)+cos(p.x*1.9+t*.5), sin(p.x*1.6-t*.6)+cos(p.y*1.2+t)); }
void main(){
  float m = clamp(uM*1.6 - aS.x*.6, 0., 1.); m = m*m*(3.-2.*m);
  vec3 a = (uMA*vec4(aA.xy, aA.z, 1.)).xyz, b = (uMB*vec4(aB.xy, aB.z, 1.)).xyz;
  vec3 p = mix(a, b, m); float l = mix(aA.w, aB.w, m);
  float mid = sin(m*3.14159);
  p += flow(p*.55 + aS.yzw*.5, uTime*.6) * mid * uSwirl * (.4+aS.w) * vec3(1.,1.,.15);
  vec3 dir = normalize(aS.yzw-.5+1e-4);
  float sc = clamp(uScatter*1.5 - (1.-aS.x)*.5, 0., 1.);
  p = mix(p, dir*(2.2+7.*aS.w) + flow(dir*2., uTime*.5)*.3, sc);
  p += flow(p*2.5, uTime*.5)*.003;
  vec3 own = mix(mix(uAccent, cA, uOwnA), mix(uAccent, cB, uOwnB), m);
  float sw = exp(-PW((p.x + p.y*.3 - uSweep)/.32, 2.));
  vec4 mv = viewMatrix*vec4(p, 1.); float d = -mv.z;
  float s0 = uPx*(.55+.75*l)*(.75+.5*aS.y)*(10./d)*(1.+sw*.25);
  float coc = abs(d-uFocus)*uCoc*(10./d); float s = max(1.15, s0) + coc;
  vC = mix(own, vec3(1.), clamp(l*l*.1 + sw*.45 + sc*.2 + uPulse*.12, 0., 1.)) * (1.+sw*.5);
  float g = mix(mix(uGa, uGb, m)*(1.-mid*.15), .75, sc);
  vA = g*(.16+.84*l) * min(1., (max(s0,.35)*max(s0,.35)+.35)/(s*s)) * smoothstep(.4, 1.6, d);
  gl_PointSize = s*1.7; gl_Position = projectionMatrix*mv;
}`;
export const dotFS = /* glsl */ `
varying vec3 vC; varying float vA; uniform float uAlpha;
void main(){ float d = length(gl_PointCoord-.5)*2.; float a = 1.-smoothstep(.45, 1., d); gl_FragColor = vec4(vC, a*vA*uAlpha); }`;

export const landVS = SQ + /* glsl */ `
attribute vec2 aG; uniform float uTravel, uTime, uPx, uEnv[64], uBand[6], uW[5], uRingT, uRingS, uWarn, uFocus, uCoc; uniform vec3 uAccent; varying vec3 vC; varying float vA;
float h2(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7)))*43758.5453); }
float vn(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h2(i),h2(i+vec2(1,0)),f.x), mix(h2(i+vec2(0,1)),h2(i+vec2(1,1)),f.x), f.y); }
float fb(vec2 p){ return vn(p)*.6+vn(p*2.1)*.28+vn(p*4.3)*.12; }
float envAt(float x){ float i = clamp(abs(x)/17.*63., 0., 62.); int a = int(i); return mix(uEnv[a], uEnv[a+1], fract(i)); }
float bandAt(float x){ float i = clamp((x+7.5)/15.*5., 0., 4.999); int a = int(i); float f = fract(i); return mix(uBand[a], uBand[min(a+1,5)], f*f*(3.-2.*f)); }
void main(){
  float x = aG.x*21., z0 = -38.+aG.y*46., dz = 46./DZ;
  float z = z0 + fract(uTravel/dz)*dz; vec2 q = vec2(x, z-uTravel);
  float far = smoothstep(-38., -20., z), hgt=0., br=0.; vec3 tint = uAccent; float vis = 1.;
  float calm = (sin(q.x*.42+uTime*.5)+sin(q.y*.5+q.x*.21+uTime*.35))*.17 + fb(q*.45)*.35;
  hgt += uW[0]*calm; br += uW[0]*(.25+calm*1.1);
  float side = smoothstep(2.2, 10., abs(x)); float rid = fb(q*vec2(.28,.2))*fb(q*.5+9.)*2.; float gm = side*rid*6.2 + fb(q*.7)*.25;
  hgt += uW[1]*gm*0.; br += 0.;
  float e = envAt(x)*(.35+.65*abs(sin(x*1.9+uTime*2.)))*exp(-PW((z+5.5)/4.5,2.)); float lim = 1.9; float vh = min(e*2.15, lim);
  hgt += uW[2]*(vh+calm*.3); br += uW[2]*(.18+vh*.6); tint = mix(tint, vec3(1.,.22,.2), uW[2]*smoothstep(1.75,1.9,e*2.15)*uWarn);
  float bz = exp(-PW((z+5.)/4.,2.)); float bh = (bandAt(x)*1.25+1.1)*bz*(.86+.14*sin(uTime*7.+floor((x+7.5)/3.)*1.7))*smoothstep(11.,8.,abs(x));
  hgt += uW[3]*(bh+calm*.25); br += uW[3]*(.14+bh*.42);
  vec2 cell = vec2(x/1.25, q.y/1.25); vec2 id = floor(cell), cf = abs(fract(cell)-.5); float cap = step(max(cf.x,cf.y), .42);
  float wav = PW(max(0., sin(id.x*.55 - id.y*.4 - uTime*3.2)), 6.); float kh = cap*(.35 - wav*.3) ; hgt += uW[4]*kh; br += uW[4]*(.12+cap*.22+wav*cap*1.1);
  float r = length(vec2(x, z+1.)); float ring = uRingS*exp(-PW((r-uRingT*26.)/1.3,2.))*exp(-uRingT*1.6); hgt += ring*.7; br += ring*1.5;
  vec4 mv = viewMatrix*vec4(x, -3.05+hgt, z, 1.); float d = -mv.z;
  float s0 = uPx*(10./d)*(.8+br*.35), coc = abs(d-uFocus)*uCoc*.6*(10./d), s = max(1.1,s0)+coc;
  vC = mix(tint, vec3(1.), clamp(br*.16-.06+ring*.4,0.,.6))*(.5+br*.75);
  vA = far*smoothstep(1.2,4.,d)*min(1., (s0*s0+.3)/(s*s))*clamp(.12+br*.8,0.,1.);
  gl_PointSize = s*1.7; gl_Position = projectionMatrix*mv;
}`;

export const panelVS = /* glsl */ `varying vec2 vU; varying vec3 vN, vP; void main(){ vU=uv; vN=normalize((modelMatrix*vec4(normal,0.)).xyz); vec4 w=modelMatrix*vec4(position,1.); vP=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const panelFS = SQ + /* glsl */ `
uniform sampler2D uA, uB; uniform float uMix, uShow, uSheen, uPulse; uniform vec2 uO, uO0; uniform vec3 uAccent, uCam; varying vec2 vU; varying vec3 vN, vP;
const vec2 S = vec2(6.7,4.775);
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)))*43758.5453); }
float rr(vec2 p, vec2 b, float r){ vec2 q=abs(p)-b+r; return length(max(q,0.))+min(max(q.x,q.y),0.)-r; }
// stipple dissolve: grows from the origin; at the front only dots are left
float dis(vec2 u, vec2 o, float m, out float front){ float d = length((u-o)*S)/7.2 + (h(floor(u*S*9.))-.5)*.05; float e = m*1.35 - d; front = exp(-PW((e-.1)/.1,2.)); 
  vec2 c = fract(u*S*26.)-.5; float dotr = clamp(e*3.2,0.,.8); return max(step(length(c), dotr), smoothstep(.2,.3,e)); }
void main(){
  vec2 u = vec2(vU.x, 1.-vU.y); float f0, f1; float s = dis(u, uO0, uShow, f0); float m = uMix>=1. ? 1. : dis(u, uO, uMix, f1); if (uMix>=1.||uMix<=0.) f1=0.; if (uShow>=1.) f0=0.;
  vec3 a = texture2D(uA, vU, -.7).rgb, b = texture2D(uB, vU, -.7).rgb; vec3 c = mix(a, b, m); c = c*1.22;
  float sd = rr((vU-.5)*S, S*.5, .17), w = fwidth(sd); float mask = 1.-smoothstep(-w, w*.5, sd);
  c += uAccent*(f0*.9+f1*.65)*step(.35, h(floor(u*S*30.)));
  float edge = smoothstep(-.02-w, -w, sd); float fres = PW(1.-abs(dot(normalize(uCam-vP), vN)), 2.5);
  c += edge*(vec3(.22)+uAccent*.35)*(.5+.5*vU.y) + fres*uAccent*.2;
  float sh = exp(-PW((vU.x+vU.y*.35 - uSheen)/.07,2.)); c += sh*vec3(.07);
  c += uAccent*uPulse*.05;
  if (mask*s < .02) discard; gl_FragColor = vec4(c, mask*s);
}`;
export const glowFS = SQ + /* glsl */ `uniform vec3 uAccent; uniform float uI; varying vec2 vU; void main(){ float d=length((vU-.5)*2.); float a = PW(max(0.,1.-d),2.2)*uI; gl_FragColor = vec4(uAccent*a, a); }`;
export const bgFS = SQ + /* glsl */ `uniform vec3 uAccent; uniform float uI, uT, uGame; varying vec2 vU;
float hh(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7)))*43758.5453); } float vn2(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(hh(i),hh(i+vec2(1,0)),f.x), mix(hh(i+vec2(0,1)),hh(i+vec2(1,1)),f.x), f.y); } float fbm2(vec2 p){ return vn2(p)*.55+vn2(p*2.1)*.27+vn2(p*4.3)*.18; }
void main(){ vec2 p=(vU-.5)*vec2(1.78,1.); float hz = exp(-PW((p.y+.02)/.16,2.)); vec3 c = vec3(.012,.013,.02) + uAccent*(hz*.07*uI + .05*uI*exp(-dot(p-vec2(.3*sin(uT*.2),.12),p-vec2(.3*sin(uT*.2),.12))*3.5)); 
  vec2 g = p*46.; vec2 id = floor(g), f = fract(g)-.5; float r0 = fract(sin(dot(id,vec2(127.1,311.7)))*43758.5); vec2 o = (vec2(fract(r0*57.), fract(r0*91.))-.5)*.7; float st = step(.86, r0)*smoothstep(.10+.07*fract(r0*13.), .0, length(f-o))*(.35+.65*fract(r0*31.));
  float neb = fbm2(p*1.6+vec2(uT*.02,0.))*fbm2(p*3.1+7.); c += uGame*(vec3(.85,.8,1.)*st + vec3(.20,.07,.42)*neb*.9 + vec3(.32,.10,.28)*fbm2(p*2.2+3.)*neb*.8); gl_FragColor=vec4(c,1.); }`;
export const endFS = /* glsl */ `uniform sampler2D tDiffuse; uniform float uCA, uSeed, uFade; varying vec2 vU;
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))+uSeed)*43758.5453); }
void main(){ vec2 d = vU-.5; float r2 = dot(d,d); vec2 o = d*r2*uCA; vec3 c = vec3(texture2D(tDiffuse,vU-o).r, texture2D(tDiffuse,vU).g, texture2D(tDiffuse,vU+o).b);
  c = c/(1.+max(c-.8,0.)*.6); c *= 1.-smoothstep(.18,.62,r2)*.55; c += (h(gl_FragCoord.xy)-.5)*.006; gl_FragColor = vec4(c*uFade,1.); }`;

// ---- a drawing, flat and sharp, in one colour; it comes and goes as grain ----
export const artFS = SQ + /* glsl */ `uniform sampler2D uT; uniform vec3 uCol; uniform float uShow, uSweep, uBody, uH; varying vec2 vU; varying vec3 vP;
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)))*43758.5453); }
void main(){ vec4 t = texture2D(uT, vU, -.5); float n = h(floor(vU*vec2(textureSize(uT,0))/2.)); float s = smoothstep(n-.02, n+.06, uShow*1.1);
  float sw = exp(-PW((vP.x + vP.y*.35 - uSweep)/.55, 2.)); float l = t.r*(1.+sw*.9); float b = t.g*uBody;
  vec3 c = mix(uCol, vec3(1.), clamp(t.r*t.r*.2 + sw*t.r*.5, 0., 1.))*l*1.5 + uCol*b*(.10+.10*vU.y+sw*.07);
  float a = max(t.r, b*.86)*s; if (a < .004) discard; gl_FragColor = vec4(c*s, a); }`;
// ---- the game: a lit planet with a ring, rocks, speed lines ----
const NOISE = "float h1(vec3 p){ p=fract(p*.3183+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); } float n3(vec3 x){ vec3 i=floor(x), f=fract(x); f=f*f*(3.-2.*f); return mix(mix(mix(h1(i),h1(i+vec3(1,0,0)),f.x),mix(h1(i+vec3(0,1,0)),h1(i+vec3(1,1,0)),f.x),f.y),mix(mix(h1(i+vec3(0,0,1)),h1(i+vec3(1,0,1)),f.x),mix(h1(i+vec3(0,1,1)),h1(i+vec3(1,1,1)),f.x),f.y),f.z); } float fbm(vec3 p){ return n3(p)*.5+n3(p*2.1)*.27+n3(p*4.3)*.15+n3(p*8.7)*.08; }\n";
export const planetFS = SQ + NOISE + /* glsl */ `uniform float uT, uA; varying vec2 vU;
void main(){ vec2 p = (vU-.5)*5.6; float r = length(p); vec3 L = normalize(vec3(-.62,.5,.6)); vec3 up = normalize(vec3(.3,.86,.42)); float px = fwidth(p.x);
  vec3 col = vec3(0.); float a = 0.; float sz = -9.;
  float disc = 1.-smoothstep(1.-px*1.5, 1., r);
  if (r < 1.) { sz = sqrt(1.-r*r); vec3 n = vec3(p, sz); float lat = dot(n, up); vec3 e1 = normalize(cross(up, vec3(0,0,1))), e2 = cross(up, e1); float lon = atan(dot(n,e2), dot(n,e1)) + uT*.12;
    vec3 q = vec3(cos(lon)*sqrt(max(0.,1.-lat*lat)), lat, sin(lon)*sqrt(max(0.,1.-lat*lat))); float tb = fbm(q*vec3(2.2,5.,2.2)+3.); float band = .5+.5*sin(lat*13. + tb*5.5); float fine = fbm(q*vec3(5.,26.,5.));
    vec3 c = mix(vec3(.20,.08,.46), vec3(.80,.42,.96), band*.75+fine*.3); c = mix(c, vec3(1.,.68,.62), smoothstep(.62,.95,fine+band*.3)*.55); float df = dot(n, L); float li = smoothstep(-.12, .95, df);
    // the ring's shadow on the globe
    float k = dot(n, up)/max(.05, dot(L, up)); vec3 hit = n + L*(-k); float rs = length(hit); float shd = (k<0.) ? smoothstep(1.42,1.5,rs)*(1.-smoothstep(2.2,2.3,rs)) : 0.;
    col = c*li*(1.-shd*.55)*1.15 + vec3(.55,.35,1.)*PW(1.-sz,3.2)*(.12+li*1.1); a = disc; }
  float glow = exp(-(max(r,1.)-1.)*5.)*.34*(1.-disc)*smoothstep(-1.,1.,dot(normalize(p+1e-4), L.xy)); 
  float z = -(up.x*p.x+up.y*p.y)/up.z; vec3 rp = vec3(p, z); float rr = length(rp); float m = smoothstep(1.42,1.46,rr)*(1.-smoothstep(2.26,2.32,rr));
  if (m > 0. && (r > 1. || z > sz)) { float g = fbm(vec3(rr*9.,1.,2.))*.7 + fbm(vec3(rr*34.,4.,1.))*.5; float gap = smoothstep(.02,.05,abs(rr-1.86)); float dens = clamp(g*1.25-.12,0.,1.)*gap*m;
    float along = dot(rp, L); float offAxis = length(rp - L*along); float sh = along < 0. ? smoothstep(.93,1.05,offAxis) : 1.;
    vec3 rc = mix(vec3(.42,.26,.72), vec3(1.,.84,.92), g)*(.10+.95*sh); float al = dens*.9; col = col*(1.-al) + rc*al; a = max(a, al); }
  col += vec3(.55,.32,1.)*glow; gl_FragColor = vec4(col*uA, max(a, glow)*uA); }`;
export const rockVS = NOISE + /* glsl */ `uniform float uS; varying vec3 vN, vQ; void main(){ vec3 n = normalize(position); float d = .78+.5*fbm(n*1.7+uS)+.12*n3(n*6.+uS); vec3 p = n*d; vQ = p; vN = n; vec4 w = modelMatrix*vec4(p,1.); gl_Position = projectionMatrix*viewMatrix*w; }`;
export const rockFS = NOISE + /* glsl */ `uniform float uS, uHot; uniform mat4 uR; varying vec3 vN, vQ; void main(){ vec3 n = normalize(cross(dFdx(vQ), dFdy(vQ))); n = normalize((uR*vec4(n,0.)).xyz); if (n.z < 0.) n = -n; float g = fbm(vQ*5.+uS); vec3 L = normalize(vec3(-.62,.5,.6));
  float d = max(0., dot(n,L)); float rim = pow(1.-max(0.,n.z), 3.); vec3 c = mix(vec3(.16,.12,.24), vec3(.62,.52,.74), g)*(.12+1.15*d) + vec3(.66,.42,1.)*rim*.55 + vec3(1.,.5,.35)*uHot*.8; gl_FragColor = vec4(c,1.); }`;

// ---- the game's picture inside its window (uR = x, y, w, h in pixels from the top left) ----
export const winFS = /* glsl */ `uniform sampler2D uG; uniform vec4 uR; uniform float uA, uRad; varying vec2 vU;
void main(){ vec2 p = vec2(vU.x*1920., (1.-vU.y)*1080.) - uR.xy; vec2 u = p/uR.zw; if (u.x<0.||u.y<0.||u.x>1.||u.y>1.) discard; vec2 q = abs(p-uR.zw*.5)-uR.zw*.5+uRad; float sd = u.y > .5 ? length(max(q,0.))+min(max(q.x,q.y),0.)-uRad : -1.;
  float m = (1.-smoothstep(-1.,.5,sd))*uA; gl_FragColor = vec4(texture2D(uG, vec2(u.x,1.-u.y)).rgb*m, m); }`;
