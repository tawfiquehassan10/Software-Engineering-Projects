/* Three of the marks as solid 3D objects, ray-marched in a fragment shader. */
function sculpture(canvas, colours) {
  const gl = canvas.getContext('webgl', { alpha: true, antialias: false });
  if (!gl) return null;
  const FRAG = `
precision highp float;
uniform vec2 size, aim; uniform float time; uniform vec3 ca, cb, cc;
mat2 rot(float a){ float c=cos(a), s=sin(a); return mat2(c,-s,s,c); }
float box2(vec2 p, vec2 b){ vec2 d=abs(p)-b; return length(max(d,0.))+min(max(d.x,d.y),0.); }
float solid(float d, float z, float h){ const float r=.09; vec2 w=vec2(d,abs(z)-h)+r; return min(max(w.x,w.y),0.)+length(max(w,0.))-r; }
vec3 pose(vec3 p, vec3 at, float a, float b, float c){ p-=at; p.xz*=rot(a+aim.x*.5); p.yz*=rot(b+aim.y*.4); p.xy*=rot(c); return p; }
vec2 map(vec3 p){
  vec3 q=pose(p, vec3(.55,.68+.05*sin(time),-.2), -.5+.12*sin(time*.7), .3, .35+time*.12);
  float f=solid(min(length(abs(q.xy)-.4)-.42, box2(q.xy,vec2(.4))), q.z, .24);
  q=pose(p, vec3(-.5,-.52+.06*sin(time+2.),.45), .42, .32+.1*sin(time*.6), -time*.16);
  float s=solid((length(q.xy)-.63-.085*cos(12.*atan(q.y,q.x)))*.72, q.z, .22);
  q=pose(p, vec3(.78,-.98+.05*sin(time+4.),.1), -.6+.1*sin(time*.5), -.4, .2+.08*sin(time*.8));
  float r=solid(max(box2(q.xy,vec2(.52)), .33-length(q.xy)), q.z, .22);
  vec2 m=vec2(f,0.); if(s<m.x) m=vec2(s,1.); if(r<m.x) m=vec2(r,2.); return m;
}
void main(){
  vec2 uv=(gl_FragCoord.xy*2.-size)/min(size.x,size.y);
  vec3 ro=vec3(0,0,6.), rd=normalize(vec3(uv*1.72,-6.));
  float t=4., near=9.; vec2 m=vec2(1.);
  for(int i=0;i<64;i++){ m=map(ro+rd*t); near=min(near,m.x); if(m.x<.002||t>8.) break; t+=m.x*.85; }
  if(m.x>.02){ gl_FragColor=vec4(0.); return; }
  vec3 p=ro+rd*t; vec2 e=vec2(.004,0.);
  vec3 n=normalize(vec3(map(p+e.xyy).x-map(p-e.xyy).x, map(p+e.yxy).x-map(p-e.yxy).x, map(p+e.yyx).x-map(p-e.yyx).x));
  vec3 l=normalize(vec3(-.55,.8,.75));
  float sh=1., k=.05;
  for(int i=0;i<18;i++){ float d=map(p+n*.01+l*k).x; sh=min(sh,7.*d/k); k+=clamp(d,.04,.2); if(sh<.01) break; }
  sh=mix(.35,1.,clamp(sh,0.,1.));
  float ao=clamp(.45+map(p+n*.18).x/.18*.55,0.,1.);
  float diff=clamp(dot(n,l)*.6+.4,0.,1.);
  float spec=pow(max(dot(n,normalize(l-rd)),0.),48.);
  float rim=pow(1.-max(dot(n,-rd),0.),3.);
  vec3 base=m.y<.5?ca:(m.y<1.5?cb:cc);
  vec3 col=base*(.24+.76*diff*sh)*ao+vec3(.16)*spec*sh+base*rim*.12;
  float a=1.-smoothstep(.002,.02,m.x);
  gl_FragColor=vec4(min(col,1.)*a,a);
}`;
  const program = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, 'attribute vec2 p; void main(){ gl_Position=vec4(p,0,1); }'], [gl.FRAGMENT_SHADER, FRAG]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s, source); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { console.warn(gl.getShaderInfoLog(s)); return null; }
    gl.attachShader(program, s);
  }
  gl.linkProgram(program); gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(gl.getAttribLocation(program, 'p'));
  gl.vertexAttribPointer(gl.getAttribLocation(program, 'p'), 2, gl.FLOAT, false, 0, 0);
  const u = name => gl.getUniformLocation(program, name);
  ['ca', 'cb', 'cc'].forEach((name, i) => gl.uniform3fv(u(name), colours[i]));
  const uSize = u('size'), uAim = u('aim'), uTime = u('time');
  return (time, aim) => {
    const ratio = Math.min(1.5, devicePixelRatio || 1);
    const w = Math.round(canvas.clientWidth * ratio), h = Math.round(canvas.clientHeight * ratio);
    if (!w || !h) return;
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    gl.viewport(0, 0, w, h);
    gl.uniform2f(uSize, w, h); gl.uniform2f(uAim, aim.x, aim.y); gl.uniform1f(uTime, time);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}
