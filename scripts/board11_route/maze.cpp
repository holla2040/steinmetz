// Two-layer negotiated router for board 11. Plane pads get a stub and a via.
// Grid 0.1 mm, y up. All static clearances come from exact pad shapes.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <queue>
#include <random>
#include <string>
#include <vector>
using namespace std;
typedef unsigned char u8;
typedef unsigned short u16;
constexpr double P = 0.05, BW = 70, BH = 60;
constexpr int W = 1401, H = 1201, L = W * H, N = 2 * L;
constexpr int STEP[8] = {1, 1 + W, W, W - 1, -1, -W - 1, -W, 1 - W};
constexpr int MAXC = 6;
double CW[MAXC] = {.20, .25, .28, .45, .60, .80};
constexpr int NECK = 2, NR = 40;  // a wide net may be 0.28 wide within 2 mm of its own fine pad
double CLR = .1625, VR = .3255, EDGE = 1.021, VPAD = .1605;
inline int X(int i) { return i % W; }
inline int Y(int i) { return (i % L) / W; }
struct Pad { int net; double x, y, w, h; int thru, circ; int node; };
struct Obj {
  string name; int net, cls; bool noVia, analog, plane; int region; vector<int> pins; double wt = 1; vector<int> fine;
};
vector<Pad> pads; vector<Obj> objs;
vector<vector<pair<double, double>>> polys;
vector<u8> o1, o2, neck; vector<float> d1, d2, edgeD, nrD, anD, anyD;
void put(int i, int id, float d) {
  if (id == o1[i]) { d1[i] = min(d1[i], d); }
  else if (d < d1[i]) { o2[i] = o1[i]; d2[i] = d1[i]; o1[i] = id; d1[i] = d; }
  else if (id == o2[i]) { d2[i] = min(d2[i], d); }
  else if (d < d2[i]) { o2[i] = id; d2[i] = d; }
}
inline float foreign(int i, int net) { return o1[i] == net ? d2[i] : d1[i]; }
double shapeDist(const Pad &p, double x, double y) {
  if (p.circ) return max(0., hypot(x - p.x, y - p.y) - p.w / 2);
  return hypot(max(0., fabs(x - p.x) - p.w / 2), max(0., fabs(y - p.y) - p.h / 2));
}
void markShape(int id, double cx, double cy, double rx, double ry, int layers, double (*f)(const void *, double, double), const void *ctx) {
  const double R = 1.7;
  int x0 = max(0, (int)floor((cx - rx - R) / P)), x1 = min(W - 1, (int)ceil((cx + rx + R) / P));
  int y0 = max(0, (int)floor((cy - ry - R) / P)), y1 = min(H - 1, (int)ceil((cy + ry + R) / P));
  for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
    double d = f(ctx, x * P, y * P); if (d > R) continue;
    int i = x + W * y;
    if (layers & 1) put(i, id, d);
    if (layers & 2) put(i + L, id, d);
  }
}
struct Cap { double x0, y0, x1, y1, r; };
double capDist(const Cap &c, double x, double y) {
  double dx = c.x1 - c.x0, dy = c.y1 - c.y0, l2 = dx * dx + dy * dy;
  double t = l2 ? max(0., min(1., ((x - c.x0) * dx + (y - c.y0) * dy) / l2)) : 0;
  return max(0., hypot(x - c.x0 - t * dx, y - c.y0 - t * dy) - c.r);
}
inline bool legal(int i, const Obj &o, int cls) {
  double r = CW[cls] / 2; int j = i % L;
  if (edgeD[j] < r || nrD[j] < r + .16) return false;
  if (!o.analog && anD[j] < r + .05) return false;
  return foreign(i, o.net) >= r + CLR - 1e-5;
}
// Width class used at a node, or -1 when the net may not go there.
inline int widthAt(int i, const Obj &o) {
  if (i < L) for (int f : o.fine) { int dx = X(i) - X(f), dy = Y(i) - Y(f); if (dx * dx + dy * dy <= NR * NR) return legal(i, o, NECK) ? NECK : -1; }
  return legal(i, o, o.cls) ? o.cls : -1;
}
double polyEdge(const vector<pair<double, double>> &q, double x, double y) {
  bool in = false; double best = 1e9;
  for (size_t a = 0, b = q.size() - 1; a < q.size(); b = a++) {
    double ax = q[a].first, ay = q[a].second, bx = q[b].first, by = q[b].second;
    if ((ay > y) != (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax) in = !in;
    Cap c{ax, ay, bx, by, 0}; best = min(best, capDist(c, x, y));
  }
  return in ? best : -best;
}
vector<vector<u8>> regionOk;
inline bool canVia(int j, const Obj &o) {
  if (anyD[j] < VR + VPAD || edgeD[j] < VR || nrD[j] < VR + .16) return false;
  if (!o.analog && anD[j] < VR + .05) return false;
  if (foreign(j, o.net) < VR + CLR || foreign(j + L, o.net) < VR + CLR) return false;
  if (o.region >= 0 && !regionOk[o.region][j]) return false;
  return true;
}
// Dynamic copper of the other objects.
vector<u16> load[2][MAXC], vload[2]; vector<int> hist, vhist;  // [1] holds the nets that may not use vias
vector<int> discT[MAXC][MAXC], discTV[MAXC], discVV;  // offsets
struct Route { vector<vector<int>> paths; vector<vector<u8>> wc; vector<int> vias; double cost = 0; };
vector<Route> R;
void discs() {
  auto mk = [](double r) { vector<int> v; int k = ceil(r / P); for (int y = -k; y <= k; y++) for (int x = -k; x <= k; x++) if (P * hypot(x, y) < r - 1e-6) v.push_back(x + W * y); return v; };
  for (int a = 0; a < MAXC; a++) { for (int b = 0; b < MAXC; b++) discT[a][b] = mk(CW[a] / 2 + CW[b] / 2 + CLR); discTV[a] = mk(CW[a] / 2 + VR + CLR); }
  discVV = mk(.7064 + CLR);  // inner-layer via rings are 0.7064 mm
}
void stamp(int id, int s) {
  Route &r = R[id]; auto &ld = load[objs[id].noVia]; auto &vl = vload[objs[id].noVia];
  for (size_t p = 0; p < r.paths.size(); p++) for (size_t k = 0; k < r.paths[p].size(); k++) {
    int i = r.paths[p][k], c = r.wc[p][k];
    for (int b = 0; b < MAXC; b++) for (int d : discT[c][b]) ld[b][i + d] += s;
    for (int d : discTV[c]) vl[i % L + d] += s;
  }
  for (int j : r.vias) {
    for (int b = 0; b < MAXC; b++) for (int d : discTV[b]) { ld[b][j + d] += s; ld[b][j + L + d] += s; }
    for (int d : discVV) vl[j + d] += s;
  }
}
vector<int> G, seen, par; vector<u8> dirn; int tick = 0;
int viaCost = 900, b45 = 6, b90 = 60, price = 0; bool hard = false;
struct Q { int f, g, i; bool operator<(const Q &o) const { return f == o.f ? g < o.g : f > o.f; } };
inline int octile(int i, int j) { int x = abs(X(i) - X(j)), y = abs(Y(i) - Y(j)); return 10 * max(x, y) + 4 * min(x, y); }
// goal pad >= 0: connect the tree to that pad. goal < 0: plane stub, end on a via.
bool search(const Obj &o, Route &r, const vector<int> &tree, int goal) {
  ++tick; const int px = o.noVia ? 30 : 4;
  auto tc = [&](int c, int j) { return (load[0][c][j] ? 1 : 0) + (load[1][c][j] ? px : 0); };
  auto vc = [&](int l) { return 4 * ((vload[0][l] ? 1 : 0) + (vload[1][l] ? px : 0)); };
  int gn = goal >= 0 ? pads[goal].node : -1; bool gt = goal >= 0 && pads[goal].thru;
  auto h = [&](int i) { return goal < 0 ? 0 : octile(i, gn) + ((gt || i < L) ? 0 : viaCost); };
  priority_queue<Q> q;
  for (int i : tree) if (seen[i] != tick && widthAt(i, o) >= 0) { seen[i] = tick; G[i] = 0; par[i] = -1; dirn[i] = 9; q.push({h(i), 0, i}); }
  int best = INT32_MAX, end = -1;
  while (!q.empty()) {
    Q t = q.top(); q.pop(); int i = t.i, g = t.g;
    if (g != G[i]) continue;
    if (t.f >= best) break;
    if (goal >= 0) { if (i % L == gn && (gt || i < L)) { end = i; break; } }
    else if (canVia(i % L, o)) {
      int extra = 0;
      if (int z = vc(i % L)) { if (hard) extra = -1; else extra = price * z; }
      if (extra >= 0) { extra += hard ? 0 : vhist[i % L]; if (g + extra < best) { best = g + extra; end = i; } }
    }
    if (goal < 0 && g > (hard ? 1800 : 90000)) break;
    int pd = dirn[i];
    for (int k = 0; k < 8; k++) {
      int turn = 0;
      if (pd < 8) { int a = abs(k - pd); a = min(a, 8 - a); if (a > 2) continue; turn = a == 1 ? b45 : a == 2 ? b90 : 0; }
      int j = i + STEP[k]; int c = widthAt(j, o); if (c < 0) continue;
      int ng = g + (k & 1 ? 14 : 10) + turn;
      if (int z = tc(c, j)) { if (hard) continue; ng += price * z; }
      if (!hard) ng += hist[j];
      if (seen[j] == tick && ng >= G[j]) continue;
      seen[j] = tick; G[j] = ng; par[j] = i; dirn[j] = k; q.push({ng + h(j), ng, j});
    }
    if (goal >= 0 && !o.noVia && pd != 10 && canVia(i % L, o)) {
      int j = i < L ? i + L : i - L, l = i % L; int c = widthAt(j, o); if (c < 0) continue;
      int ng = g + viaCost;
      if (int z = vc(l)) { if (hard) continue; ng += price * z; }
      if (!hard) ng += vhist[l];
      bool near = false; for (int v : r.vias) if (v != l && octile(v, l) < 170) near = true;
      if (near) continue;
      if (seen[j] == tick && ng >= G[j]) continue;
      seen[j] = tick; G[j] = ng; par[j] = i; dirn[j] = 10; q.push({ng + h(j), ng, j});
    }
  }
  if (end < 0) return false;
  vector<int> path; for (int i = end; i >= 0; i = par[i]) path.push_back(i);
  reverse(path.begin(), path.end());
  vector<u8> wc; for (int i : path) wc.push_back(widthAt(i, o));
  for (size_t k = 1; k < path.size(); k++) if (path[k] % L == path[k - 1] % L) r.vias.push_back(path[k] % L);
  if (goal < 0) r.vias.push_back(end % L);
  r.cost += G[end] * o.wt;
  r.paths.push_back(path); r.wc.push_back(wc);
  return true;
}
mt19937 rng;
bool routeObj(int id, bool shuffled) {
  Obj &o = objs[id]; Route r;
  if (o.plane) { if (!search(o, r, {pads[o.pins[0]].node}, -1)) return false; R[id] = r; return true; }
  vector<int> left = o.pins, tree;
  auto attach = [&](int p) { tree.push_back(pads[p].node); if (pads[p].thru) tree.push_back(pads[p].node + L); };
  int s = shuffled ? rng() % left.size() : 0; attach(left[s]); left.erase(left.begin() + s);
  while (!left.empty()) {
    int bi = 0, bd = INT32_MAX;
    if (shuffled && rng() % 4 == 0) bi = rng() % left.size();
    else for (size_t k = 0; k < left.size(); k++) for (int i : tree) { int d = octile(i, pads[left[k]].node); if (d < bd) { bd = d; bi = k; } }
    if (!search(o, r, tree, left[bi])) return false;
    auto &p = r.paths.back(); tree.insert(tree.end(), p.begin(), p.end()); attach(left[bi]); left.erase(left.begin() + bi);
  }
  R[id] = r; return true;
}
bool conflicted(int id, bool bump) {
  bool bad = false; Route &r = R[id];
  for (size_t p = 0; p < r.paths.size(); p++) for (size_t k = 0; k < r.paths[p].size(); k++) { int i = r.paths[p][k]; if (load[0][r.wc[p][k]][i] || load[1][r.wc[p][k]][i]) { bad = true; if (bump) hist[i] += 12; } }
  for (int j : r.vias) if (vload[0][j] || vload[1][j]) { bad = true; if (bump) vhist[j] += 80; }
  return bad;
}
double total() { double c = 0; for (auto &r : R) c += r.cost; return c; }
void lengths(double &mm, int &v) { mm = 0; v = 0; for (auto &r : R) { v += r.vias.size(); for (auto &p : r.paths) for (size_t k = 1; k < p.size(); k++) if (p[k] % L != p[k - 1] % L) mm += P * hypot(X(p[k]) - X(p[k - 1]), Y(p[k]) - Y(p[k - 1])); } }
void save(const string &f) {
  ofstream s(f);
  for (size_t id = 0; id < objs.size(); id++) {
    s << "obj " << objs[id].name << " " << objs[id].net << " " << objs[id].cls << " " << R[id].paths.size() << "\n";
    for (size_t p = 0; p < R[id].paths.size(); p++) { auto &q = R[id].paths[p]; s << q.size(); for (size_t k = 0; k < q.size(); k++) s << " " << X(q[k]) << " " << Y(q[k]) << " " << q[k] / L << " " << (int)R[id].wc[p][k]; s << "\n"; }
    s << R[id].vias.size(); for (int j : R[id].vias) s << " " << X(j) << " " << Y(j); s << "\n";
  }
}
int main(int argc, char **argv) {
  string in = argv[1], out = argv[2]; int seed = atoi(argv[3]); viaCost = atoi(argv[4]); b45 = atoi(argv[5]); double budget = atof(argv[6]);
  rng.seed(seed); b90 = b45 * 8;
  o1.assign(N, 0); o2.assign(N, 0); d1.assign(N, 9); d2.assign(N, 9); neck.assign(L, 0); edgeD.assign(L, 0); nrD.assign(L, 9); anD.assign(L, 9); anyD.assign(L, 9);
  ifstream f(in); string t; vector<array<double, 3>> holes; struct NeckIn { int pad; int horiz; }; vector<NeckIn> necks; struct Fix { int net; Cap c; int layers; }; vector<Fix> fixes; vector<array<double, 4>> nr, an;
  while (f >> t) {
    if (t == "pad") { Pad p; f >> p.net >> p.x >> p.y >> p.w >> p.h >> p.thru >> p.circ; p.node = lround(p.x / P) + W * lround(p.y / P); pads.push_back(p); }
    else if (t == "hole") { array<double, 3> a; f >> a[0] >> a[1] >> a[2]; holes.push_back(a); }
    else if (t == "noroute" || t == "analog") { array<double, 4> a; f >> a[0] >> a[1] >> a[2] >> a[3]; (t == "analog" ? an : nr).push_back(a); }
    else if (t == "poly") { int n; f >> n; vector<pair<double, double>> q(n); for (auto &v : q) f >> v.first >> v.second; polys.push_back(q); }
    else if (t == "neck") { NeckIn n; f >> n.pad >> n.horiz; necks.push_back(n); }
    else if (t == "fixed") { Fix x; f >> x.net >> x.c.x0 >> x.c.y0 >> x.c.x1 >> x.c.y1 >> x.c.r >> x.layers; fixes.push_back(x); }
    else if (t == "obj") { Obj o; int nv, a, pl, n; f >> o.name >> o.net >> o.cls >> nv >> a >> pl >> o.region >> n; o.noVia = nv; o.analog = a; o.plane = pl; o.pins.resize(n); for (int &p : o.pins) f >> p; o.wt = o.name.rfind("OSC", 0) == 0 ? 3 : o.noVia ? 1.3 : 1; objs.push_back(o); }
  }
  for (auto &p : pads) markShape(p.net, p.x, p.y, p.w / 2, p.h / 2, p.thru ? 3 : 1, [](const void *c, double x, double y) { return shapeDist(*(const Pad *)c, x, y); }, &p);
  for (int j = 0; j < L; j++) anyD[j] = min(d1[j], d1[j + L]);
  for (auto &x : fixes) { markShape(x.net, (x.c.x0 + x.c.x1) / 2, (x.c.y0 + x.c.y1) / 2, fabs(x.c.x1 - x.c.x0) / 2 + x.c.r, fabs(x.c.y1 - x.c.y0) / 2 + x.c.r, x.layers, [](const void *c, double a, double b) { return capDist(*(const Cap *)c, a, b); }, &x.c);
    if (x.layers == 3) for (int j = 0; j < L; j++) { double d = capDist(x.c, X(j) * P, Y(j) * P); if (d < 1.5) anyD[j] = min(anyD[j], (float)d); } }
  for (int j = 0; j < L; j++) { double x = X(j) * P, y = Y(j) * P, d = min(min(x, BW - x), min(y, BH - y)); for (auto &h : holes) d = min(d, hypot(x - h[0], y - h[1]) - h[2]); edgeD[j] = d - EDGE;
    auto rd = [&](array<double, 4> &a) { return hypot(max(0., max(a[0] - x, x - a[2])), max(0., max(a[1] - y, y - a[3]))); };
    for (auto &a : nr) nrD[j] = min(nrD[j], (float)rd(a)); for (auto &a : an) anD[j] = min(anD[j], (float)rd(a)); }
  for (auto &q : polys) { vector<u8> ok(L); for (int j = 0; j < L; j++) ok[j] = polyEdge(q, X(j) * P, Y(j) * P) > .42; regionOk.push_back(ok); }
  for (auto &n : necks) for (auto &o : objs) if (find(o.pins.begin(), o.pins.end(), n.pad) != o.pins.end()) o.fine.push_back(pads[n.pad].node);
  discs(); for (auto &q : load) for (auto &v : q) v.assign(N, 0); for (auto &v : vload) v.assign(L, 0); hist.assign(N, 0); vhist.assign(L, 0); G.assign(N, 0); seen.assign(N, 0); par.assign(N, 0); dirn.assign(N, 9); R.resize(objs.size());
  int M = objs.size(); vector<int> order(M); for (int i = 0; i < M; i++) order[i] = i;
  for (auto &o : objs) for (int p : o.pins) if (widthAt(pads[p].node, o) < 0) { fprintf(stderr, "blocked pin %s pad %d at %.2f %.2f\n", o.name.c_str(), p, pads[p].x, pads[p].y); return 3; }
  if (argc > 7) { // repair: keep a solved plan and re-route only the named objects around it
    ifstream g(argv[7]); string w, nm; int net, c, np;
    for (int id = 0; id < (int)objs.size(); id++) { g >> w >> nm >> net >> c >> np; if (nm != objs[id].name) return 5; Route r; for (int p = 0; p < np; p++) { int n; g >> n; vector<int> q; vector<u8> k; for (int z = 0; z < n; z++) { int x, y, l, cc; g >> x >> y >> l >> cc; q.push_back(x + W * y + L * l); k.push_back(cc); } r.paths.push_back(q); r.wc.push_back(k); } int nv; g >> nv; for (int z = 0; z < nv; z++) { int x, y; g >> x >> y; r.vias.push_back(x + W * y); } R[id] = r; stamp(id, 1); }
    vector<int> S; for (int a = 8; a < argc; a++) for (int id = 0; id < (int)objs.size(); id++) if (objs[id].name == argv[a]) S.push_back(id);
    for (int id : S) stamp(id, -1); hard = true; double best = 1e18; vector<Route> keep; int found = 0, tries = 0; auto t1 = chrono::steady_clock::now();
    while (chrono::duration<double>(chrono::steady_clock::now() - t1).count() < budget) { tries++; shuffle(S.begin(), S.end(), rng); vector<int> done; double cost = 0; bool ok = true;
      for (int id : S) { R[id] = Route(); if (!routeObj(id, true)) { ok = false; break; } stamp(id, 1); done.push_back(id); cost += R[id].cost; }
      if (ok) { found++; if (cost < best) { best = cost; keep = R; } } for (int id : done) stamp(id, -1); }
    if (!found) { printf("no legal repair in %d tries\n", tries); return 1; }
    R = keep; double mm; int v; lengths(mm, v); save(out); printf("repair: %d of %d tries legal, total %.1f mm %d vias\n", found, tries, mm, v); return 0;
  }
  auto t0 = chrono::steady_clock::now(); auto el = [&] { return chrono::duration<double>(chrono::steady_clock::now() - t0).count(); };
  // Negotiate a set of objects until none of them conflict.
  auto negotiate = [&](vector<int> set, int maxIt, const char *what) -> bool {
    vector<u8> again(M, 1); double pr = 20; fill(hist.begin(), hist.end(), 0); fill(vhist.begin(), vhist.end(), 0);
    for (int it = 0; it < maxIt; it++) {
      price = min(250., pr); pr *= 1.15;
      if (it) shuffle(set.begin(), set.end(), rng);
      for (int id : set) if (again[id] || it == 1) { stamp(id, -1); R[id] = Route(); if (!routeObj(id, it > 0 && it % 3 == 0)) { fprintf(stderr, "no path for %s\n", objs[id].name.c_str()); return false; } stamp(id, 1); }
      int bad = 0; string names; for (int id : set) { stamp(id, -1); again[id] = conflicted(id, true); stamp(id, 1); if (again[id]) { bad++; names += " " + objs[id].name; } }
      if (it % 40 == 0 || !bad) { double mm; int v; lengths(mm, v); fprintf(stderr, "seed %d %s it %d conflicts %d  %.0f mm %d vias  %.0fs%s\n", seed, what, it, bad, mm, v, el(), bad && bad < 9 ? names.c_str() : ""); }
      if (!bad) return true;
    }
    return false;
  };
  vector<int> first, rest; for (int i = 0; i < M; i++) (objs[i].noVia ? first : rest).push_back(i);
  if (!negotiate(first, 300, "no-via nets")) return 1;
  { vector<int> all(M); for (int i = 0; i < M; i++) all[i] = i; if (!negotiate(all, 500, "all nets")) return 1; }
  // Everything is legal. Re-route small groups with the rest fixed and keep what gets cheaper.
  hard = true;
  for (int id = 0; id < M; id++) { stamp(id, -1); Route old = R[id]; if (!routeObj(id, false)) R[id] = old; stamp(id, 1); }
  double cur = total(); long tries = 0, wins = 0; vector<int> cx(M), cy(M);
  double bestCost = cur; vector<Route> bestR = R; double temp0 = 120;
  while (el() < budget) {
    tries++; double temp = temp0 * max(0., 1 - el() / budget / .85);
    int a = rng() % M; int k = 1 + rng() % 4; vector<int> S{a};
    if (k > 1) { // neighbours: objects with copper near a random point of a
      auto &p = R[a].paths[rng() % R[a].paths.size()]; int c = p[rng() % p.size()]; vector<pair<int, int>> near;
      for (int b = 0; b < M; b++) if (b != a) { int d = INT32_MAX; for (auto &q : R[b].paths) for (size_t z = 0; z < q.size(); z += 4) d = min(d, octile(q[z], c)); near.push_back({d, b}); }
      sort(near.begin(), near.end()); for (int z = 0; z < k - 1 && z < 6; z++) { int pick = min<int>(near.size() - 1, z + rng() % 3); int b = near[pick].second; if (find(S.begin(), S.end(), b) == S.end()) S.push_back(b); }
    }
    vector<Route> old; double was = 0; for (int id : S) { stamp(id, -1); old.push_back(R[id]); was += R[id].cost; }
    vector<int> T = S; shuffle(T.begin(), T.end(), rng); double now = 0; bool good = true; vector<int> done;
    for (int id : T) { R[id] = Route(); if (!routeObj(id, true)) { good = false; break; } stamp(id, 1); done.push_back(id); now += R[id].cost; if (now > was + 6 * temp) { good = false; break; } }
    double u = (rng() % 1000000 + 1) / 1e6;
    if (good && now <= was - temp * log(u)) { if (now < was) wins++; cur += now - was; if (cur < bestCost - 1e-9) { bestCost = cur; bestR = R; } }
    else { for (int id : done) stamp(id, -1); for (size_t z = 0; z < S.size(); z++) R[S[z]] = old[z]; for (int id : S) stamp(id, 1); }
  }
  R = bestR; double mm; int v; lengths(mm, v); save(out);
  printf("seed %d via %d bend %d cost %.0f length %.1f vias %d tries %ld wins %ld\n", seed, viaCost, b45, bestCost, mm, v, tries, wins);
  return 0;
}
