// Two-layer negotiated router for the placement replay. Any outline, pads at any angle.
// Every track laid, ripped up and laid again is logged in the order it happened.
// usage: anneal_route <in> <out> <seed> <via cost, mm> <bend cost> <seconds>
#include <algorithm>
#include <array>
#include <chrono>
#include <climits>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <queue>
#include <random>
#include <string>
#include <vector>
using namespace std;
typedef unsigned char u8;
typedef unsigned short u16;
typedef pair<double, double> Pt;

double P, BW, BH, CLR, VR, VPAD, EDGE, VEDGE, RING, FINE;
int W, H, L, N, STEP[8];
vector<double> CW;
inline int X(int i) { return i % W; }
inline int Y(int i) { return (i % L) / W; }
struct Pad { int net, layers, access; double x, y, w, h, c, s; int round, node; };
struct Net { string name; int id, cls, neck, area, plane; vector<int> pins, fine; };
vector<Pad> pads;
vector<Net> nets;
vector<int> o1, o2;
vector<float> d1, d2, edgeD, holeD, keepD, areaD, smdD;
vector<u8> dead;

void put(int i, int id, float d) {
  if (id == o1[i]) d1[i] = min(d1[i], d);
  else if (d < d1[i]) { o2[i] = o1[i]; d2[i] = d1[i]; o1[i] = id; d1[i] = d; }
  else if (id == o2[i]) d2[i] = min(d2[i], d);
  else if (d < d2[i]) { o2[i] = id; d2[i] = d; }
}
inline float foreign(int i, int net) { return o1[i] == net ? d2[i] : d1[i]; }
inline bool inOwn(int i, int net) { return (o1[i] == net && d1[i] <= 0) || (o2[i] == net && d2[i] <= 0); }
double padDist(const Pad &p, double x, double y) {
  double dx = x - p.x, dy = y - p.y;
  if (p.round) return max(0., hypot(dx, dy) - p.w);
  double u = fabs(dx * p.c + dy * p.s) - p.w, v = fabs(-dx * p.s + dy * p.c) - p.h;
  return hypot(max(0., u), max(0., v));
}
double segDist(double x, double y, const array<double, 4> &q) {
  double dx = q[2] - q[0], dy = q[3] - q[1], l = dx * dx + dy * dy;
  double t = l ? max(0., min(1., ((x - q[0]) * dx + (y - q[1]) * dy) / l)) : 0;
  return hypot(x - q[0] - t * dx, y - q[1] - t * dy);
}
double rectDist(double x, double y, const array<double, 4> &r) { return hypot(max(0., max(r[0] - x, x - r[2])), max(0., max(r[1] - y, y - r[3]))); }

inline bool legal(int i, const Net &n, int cls) {
  double r = CW[cls] / 2; int j = i % L;
  if (foreign(i, n.id) < r + CLR) return false;
  if (inOwn(i, n.id)) return true;  // a pad may sit closer to the edge than a track is allowed to
  return edgeD[j] >= r + EDGE && holeD[j] >= r + EDGE && keepD[j] >= r + .05 && (n.area || areaD[j] >= r + .05);
}
const double NECK = 2.0;
inline int widthAt(int i, const Net &n) {
  for (int f : n.fine) {
    double dx = P * (X(i) - X(f)), dy = P * (Y(i) - Y(f));
    if (i / L == f / L && dx * dx + dy * dy <= NECK * NECK) return legal(i, n, n.neck) ? n.neck : -1;
  }
  return legal(i, n, n.cls) ? n.cls : -1;
}
inline bool canVia(int j, const Net &n) {
  if (edgeD[j] < VR + VEDGE || holeD[j] < VR + EDGE || keepD[j] < VR + .05 || (!n.area && areaD[j] < VR + .05)) return false;
  return smdD[j] >= VR + VPAD && foreign(j, n.id) >= VR + CLR && foreign(j + L, n.id) >= VR + CLR;
}

vector<vector<u16>> load_;
vector<u16> vload;
vector<int> hist, vhist, discVV;
vector<vector<vector<int>>> discT;
vector<vector<int>> discTV;
struct Route { vector<vector<int>> paths; vector<vector<u8>> wc; vector<int> vias; double cost = 0; int open = 0; };
vector<Route> R;
void discs() {
  auto mk = [](double r) { vector<int> v; int k = ceil(r / P); for (int y = -k; y <= k; y++) for (int x = -k; x <= k; x++) if (P * hypot(x, y) < r - 1e-6) v.push_back(x + W * y); return v; };
  size_t C = CW.size(); discT.assign(C, vector<vector<int>>(C)); discTV.resize(C);
  for (size_t a = 0; a < C; a++) { for (size_t b = 0; b < C; b++) discT[a][b] = mk((CW[a] + CW[b]) / 2 + CLR); discTV[a] = mk(CW[a] / 2 + VR + CLR); }
  discVV = mk(RING + CLR);
}
void stamp(int id, int s) {
  Route &r = R[id];
  auto add = [&](vector<u16> &v, int k) { if (k >= 0 && k < (int)v.size()) v[k] += s; };
  for (size_t p = 0; p < r.paths.size(); p++) for (size_t k = 0; k < r.paths[p].size(); k++) {
    int i = r.paths[p][k], c = r.wc[p][k];
    for (size_t b = 0; b < CW.size(); b++) for (int d : discT[c][b]) add(load_[b], i + d);
    for (int d : discTV[c]) add(vload, i % L + d);
  }
  for (int j : r.vias) {
    for (size_t b = 0; b < CW.size(); b++) for (int d : discTV[b]) { add(load_[b], j + d); add(load_[b], j + L + d); }
    for (int d : discVV) add(vload, j + d);
  }
}

vector<int> G, seen, par;
vector<u8> dirn;
int tick = 0, viaCost, b45, b90, price = 0;
bool hard = false;
double cap = 1e9;  // a path dearer than this is of no use
struct Q { int f, g, i; bool operator<(const Q &o) const { return f == o.f ? g < o.g : f > o.f; } };
inline int octile(int i, int j) { int x = abs(X(i) - X(j)), y = abs(Y(i) - Y(j)); return 10 * max(x, y) + 4 * min(x, y); }
// goal >= 0 joins the tree to that pad. goal < 0 drops to a plane: a short stub that ends on a via.
bool search(const Net &n, Route &r, const vector<int> &tree, int goal) {
  ++tick; const double most = cap - r.cost;
  int gn = goal >= 0 ? pads[goal].node : -1, gl = goal >= 0 ? pads[goal].access : 3;
  auto h = [&](int i) { return goal < 0 ? 0 : octile(i, gn) + ((gl >> (i / L)) & 1 ? 0 : viaCost); };
  priority_queue<Q> q;
  for (int i : tree) if (seen[i] != tick && widthAt(i, n) >= 0) { seen[i] = tick; G[i] = 0; par[i] = -1; dirn[i] = 9; q.push({h(i), 0, i}); }
  int best = INT_MAX, end = -1;
  while (!q.empty()) {
    Q t = q.top(); q.pop(); int i = t.i, g = t.g;
    if (g != G[i]) continue;
    if (t.f >= best) break;
    if (goal >= 0) { if (i % L == gn && (gl >> (i / L)) & 1) { end = i; break; } }
    else if (canVia(i % L, n)) {
      int extra = vload[i % L] ? (hard ? -1 : 4 * price) : 0;
      if (extra >= 0) { if (!hard) extra += vhist[i % L]; if (g + extra < best) { best = g + extra; end = i; } }
    }
    if (goal < 0 && g > 10 * 5 / P && end < 0 && hard) break;
    int pd = dirn[i];
    for (int k = 0; k < 8; k++) {
      int turn = 0;
      if (pd < 8) { int a = abs(k - pd); a = min(a, 8 - a); if (a > 2) continue; turn = a == 1 ? b45 : a == 2 ? b90 : 0; }
      int x = X(i), y = Y(i);
      if ((x == 0 && k >= 3 && k <= 5) || (x == W - 1 && (k <= 1 || k == 7)) || (y == 0 && k >= 5) || (y == H - 1 && k >= 1 && k <= 3)) continue;
      int j = i + STEP[k], c = widthAt(j, n); if (c < 0) continue;
      int ng = g + (k & 1 ? 14 : 10) + turn;
      if (load_[c][j]) { if (hard) continue; ng += price; }
      if (!hard) ng += hist[j];
      if ((seen[j] == tick && ng >= G[j]) || ng + h(j) > most) continue;
      seen[j] = tick; G[j] = ng; par[j] = i; dirn[j] = k; q.push({ng + h(j), ng, j});
    }
    if (goal >= 0 && pd != 10 && canVia(i % L, n)) {
      int l = i % L, j = i < L ? i + L : l, c = widthAt(j, n); if (c < 0) continue;
      int ng = g + viaCost;
      if (vload[l]) { if (hard) continue; ng += 4 * price; }
      if (!hard) ng += vhist[l];
      bool near = false; for (int v : r.vias) if (v != l && P * hypot(X(v) - X(l), Y(v) - Y(l)) < 2 * VR + CLR) near = true;
      if (near || (seen[j] == tick && ng >= G[j]) || ng + h(j) > most) continue;
      seen[j] = tick; G[j] = ng; par[j] = i; dirn[j] = 10; q.push({ng + h(j), ng, j});
    }
  }
  if (end < 0) return false;
  vector<int> path; for (int i = end; i >= 0; i = par[i]) path.push_back(i);
  reverse(path.begin(), path.end());
  vector<u8> wc; for (int i : path) wc.push_back(widthAt(i, n));
  for (size_t k = 1; k < path.size(); k++) if (path[k] % L == path[k - 1] % L) r.vias.push_back(path[k] % L);
  if (goal < 0) r.vias.push_back(end % L);
  r.cost += G[end]; r.paths.push_back(path); r.wc.push_back(wc);
  return true;
}
// A pin is walled in when a track leaving it cannot get out of a small pocket.
bool walledIn(const Net &n, int p) {
  vector<int> q; ++tick;
  for (int l = 0; l < 2; l++) { int i = pads[p].node + l * L; if ((pads[p].access >> l) & 1 && widthAt(i, n) >= 0) { seen[i] = tick; q.push_back(i); } }
  for (size_t k = 0; k < q.size(); k++) {
    if (q.size() > 30000) return false;
    int i = q[k], x = X(i), y = Y(i);
    if (n.plane && canVia(i % L, n)) return false;
    for (int s = 0; s < 8; s += 2) {
      if ((x == 0 && s == 4) || (x == W - 1 && s == 0) || (y == 0 && s == 6) || (y == H - 1 && s == 2)) continue;
      int j = i + STEP[s]; if (seen[j] != tick && widthAt(j, n) >= 0) { seen[j] = tick; q.push_back(j); }
    }
    if (canVia(i % L, n)) { int j = i < L ? i + L : i - L; if (seen[j] != tick) { seen[j] = tick; q.push_back(j); } }
  }
  return true;
}
mt19937 rng;
Route routeNet(int id, bool shuffled) {
  Net &n = nets[id]; Route r;
  if (n.plane) {
    int p = n.pins[0]; vector<int> t; for (int l = 0; l < 2; l++) if ((pads[p].access >> l) & 1) t.push_back(pads[p].node + l * L);
    if (dead[p] || !search(n, r, t, -1)) r.open = 1;
    return r;
  }
  vector<int> left = n.pins; int groups = 0;
  while (!left.empty()) {
    groups++; vector<int> tree, later;
    auto attach = [&](int p) { for (int l = 0; l < 2; l++) if ((pads[p].access >> l) & 1) tree.push_back(pads[p].node + l * L); };
    int s = shuffled ? rng() % left.size() : 0; bool lone = dead[left[s]]; attach(left[s]); left.erase(left.begin() + s);
    if (lone) continue;
    while (!left.empty()) {
      int bi = 0, bd = INT_MAX;
      if (shuffled && rng() % 4 == 0) bi = rng() % left.size();
      else for (size_t k = 0; k < left.size(); k++) for (int i : tree) { int d = octile(i, pads[left[k]].node); if (d < bd) { bd = d; bi = k; } }
      int p = left[bi]; left.erase(left.begin() + bi);
      if (dead[p] || !search(n, r, tree, p)) { later.push_back(p); continue; }
      auto &q = r.paths.back(); tree.insert(tree.end(), q.begin(), q.end()); attach(p);
    }
    left = later;
  }
  r.open = groups - 1;
  return r;
}
int conflicts(int id, bool bump) {
  int bad = 0; Route &r = R[id];
  for (size_t p = 0; p < r.paths.size(); p++) for (size_t k = 0; k < r.paths[p].size(); k++) { int i = r.paths[p][k]; if (load_[r.wc[p][k]][i]) { bad++; if (bump) hist[i] += 12; } }
  for (int j : r.vias) if (vload[j]) { bad++; if (bump) vhist[j] += 80; }
  return bad;
}
// How much other copper a route runs over, and what the search paid for that.
int pressure(const Route &r) {
  int s = 0;
  for (size_t p = 0; p < r.paths.size(); p++) for (size_t k = 0; k < r.paths[p].size(); k++) s += load_[r.wc[p][k]][r.paths[p][k]];
  for (int j : r.vias) s += vload[j];
  return s;
}
double toll(const Route &r) {
  double s = 0;
  for (size_t p = 0; p < r.paths.size(); p++) for (size_t k = 1; k < r.paths[p].size(); k++) {
    int i = r.paths[p][k];
    if (i % L == r.paths[p][k - 1] % L) s += vload[i % L] ? 4 * price : 0;
    else s += load_[r.wc[p][k]][i] ? price : 0;
  }
  return s;
}
void lengths(double &mm, int &v, int &open) {
  mm = 0; v = open = 0;
  for (auto &r : R) { v += r.vias.size(); open += r.open; for (auto &p : r.paths) for (size_t k = 1; k < p.size(); k++) if (p[k] % L != p[k - 1] % L) mm += P * hypot(X(p[k]) - X(p[k - 1]), Y(p[k]) - Y(p[k - 1])); }
}

FILE *out;
void logRoute(int id) {
  Route &r = R[id]; fprintf(out, "lay %d %zu", id, r.paths.size());
  for (size_t p = 0; p < r.paths.size(); p++) {
    auto &q = r.paths[p]; auto &w = r.wc[p]; vector<array<int, 4>> c;
    auto wid = [&](size_t k) { return CW[w[k]] <= CW[w[k + 1]] ? w[k] : w[k + 1]; };  // class of the piece k to k+1
    for (size_t k = 0; k < q.size(); k++) {
      bool keep = k == 0 || k + 1 == q.size() || q[k] - q[k - 1] != q[k + 1] - q[k] || wid(k) != wid(k - 1);
      if (keep) c.push_back({X(q[k]), Y(q[k]), q[k] / L, k + 1 < q.size() ? wid(k) : 0});
    }
    fprintf(out, " %zu", c.size()); for (auto &a : c) fprintf(out, " %d %d %d %d", a[0], a[1], a[2], a[3]);
  }
  fprintf(out, " %zu", r.vias.size()); for (int j : r.vias) fprintf(out, " %d %d", X(j), Y(j)); fprintf(out, " %d\n", r.open);
}
int main(int argc, char **argv) {
  if (argc < 7) return 2;
  ifstream f(argv[1]); out = fopen(argv[2], "w"); int seed = atoi(argv[3]); double budget = atof(argv[6]); rng.seed(seed);
  string t; vector<array<double, 4>> outline, keep, area; vector<array<double, 3>> holes; vector<int> finePads;
  while (f >> t) {
    if (t == "board") f >> P >> BW >> BH;
    else if (t == "rules") f >> CLR >> VR >> VPAD >> EDGE >> VEDGE >> RING >> FINE;
    else if (t == "widths") { int n; f >> n; CW.resize(n); for (double &w : CW) f >> w; }
    else if (t == "seg" || t == "keep" || t == "area") { array<double, 4> a; f >> a[0] >> a[1] >> a[2] >> a[3]; (t == "seg" ? outline : t == "keep" ? keep : area).push_back(a); }
    else if (t == "hole") { array<double, 3> a; f >> a[0] >> a[1] >> a[2]; holes.push_back(a); }
    else if (t == "pad") { Pad p; double deg; f >> p.net >> p.layers >> p.access >> p.x >> p.y >> p.w >> p.h >> deg >> p.round; p.c = cos(deg * M_PI / 180); p.s = sin(deg * M_PI / 180); pads.push_back(p); }
    else if (t == "net") { Net n; int k; f >> n.name >> n.id >> n.cls >> n.neck >> n.area >> n.plane >> k; n.pins.resize(k); for (int &p : n.pins) f >> p; nets.push_back(n); }
  }
  W = lround(BW / P) + 1; H = lround(BH / P) + 1; L = W * H; N = 2 * L; int st[8] = {1, 1 + W, W, W - 1, -1, -W - 1, -W, 1 - W}; copy(st, st + 8, STEP);
  viaCost = lround(atof(argv[4]) / P * 10); b45 = atoi(argv[5]); b90 = b45 * 8;
  o1.assign(N, -1); o2.assign(N, -1); d1.assign(N, 9); d2.assign(N, 9); smdD.assign(L, 9); edgeD.resize(L); holeD.assign(L, 9); keepD.assign(L, 9); areaD.assign(L, 9); dead.assign(pads.size(), 0);
  for (auto &p : pads) {
    p.node = max(0, min(W - 1, (int)lround(p.x / P))) + W * max(0, min(H - 1, (int)lround(p.y / P)));
    double e = (p.round ? p.w : hypot(p.w, p.h)) + 1.6; int x0 = max(0, (int)((p.x - e) / P)), x1 = min(W - 1, (int)((p.x + e) / P) + 1), y0 = max(0, (int)((p.y - e) / P)), y1 = min(H - 1, (int)((p.y + e) / P) + 1);
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { double d = padDist(p, x * P, y * P); if (d > 1.6) continue; int j = x + W * y; if (p.layers & 1) put(j, p.net, d); if (p.layers & 2) put(j + L, p.net, d); smdD[j] = min(smdD[j], (float)d); }
  }
  for (int j = 0; j < L; j++) {
    double x = X(j) * P, y = Y(j) * P, d = 9; bool in = false;
    for (auto &q : outline) { d = min(d, segDist(x, y, q)); if ((q[1] > y) != (q[3] > y) && x < (q[2] - q[0]) * (y - q[1]) / (q[3] - q[1]) + q[0]) in = !in; }
    edgeD[j] = in ? d : -d;
    for (auto &q : holes) holeD[j] = min(holeD[j], (float)(hypot(x - q[0], y - q[1]) - q[2]));
    for (auto &q : keep) keepD[j] = min(keepD[j], (float)rectDist(x, y, q));
    for (auto &q : area) areaD[j] = min(areaD[j], (float)rectDist(x, y, q));
  }
  int M = nets.size(), C = CW.size();
  for (auto &n : nets) if (n.neck != n.cls) for (int p : n.pins) if (2 * min(pads[p].w, pads[p].h) < max(FINE, CW[n.cls])) for (int l = 0; l < 2; l++) if ((pads[p].access >> l) & 1) n.fine.push_back(pads[p].node + l * L);
  discs(); load_.assign(C, vector<u16>(N, 0)); vload.assign(L, 0); hist.assign(N, 0); vhist.assign(L, 0); G.assign(N, 0); seen.assign(N, 0); par.assign(N, 0); dirn.assign(N, 9); R.resize(M);
  for (auto &n : nets) for (int p : n.pins) if (walledIn(n, p)) dead[p] = 1;
  auto t0 = chrono::steady_clock::now(); auto el = [&] { return chrono::duration<double>(chrono::steady_clock::now() - t0).count(); };
  vector<int> order(M); vector<double> span(M);
  for (int i = 0; i < M; i++) { order[i] = i; double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; for (int p : nets[i].pins) { x0 = min(x0, pads[p].x); x1 = max(x1, pads[p].x); y0 = min(y0, pads[p].y); y1 = max(y1, pads[p].y); } span[i] = nets[i].plane ? 0 : x1 - x0 + y1 - y0 + (rng() % 100) * .02; }
  sort(order.begin(), order.end(), [&](int a, int b) { return span[a] < span[b]; });

  // Negotiate: tracks may overlap at a price that rises until nobody wants to.
  vector<u8> again(M, 1); double pr = 20; int it = 0, least = M + 1, since = 0; bool clean = false;
  for (; it < 200 && el() < budget * .6 && since < 45; it++) {
    price = min(300., pr); pr *= 1.15; if (it) shuffle(order.begin(), order.end(), rng);
    for (int id : order) if (again[id]) { stamp(id, -1); R[id] = routeNet(id, it > 0 && it % 3 == 0); stamp(id, 1); logRoute(id); }
    vector<int> bad; for (int id : order) { stamp(id, -1); again[id] = conflicts(id, true) > 0; stamp(id, 1); if (again[id]) bad.push_back(id); }
    fprintf(out, "clash %zu", bad.size()); for (int id : bad) fprintf(out, " %d", id); fprintf(out, "\n");
    if (bad.empty()) { clean = true; break; }
    if ((int)bad.size() < least) { least = bad.size(); since = 0; } else since++;
  }
  // Whatever still overlaps comes off, worst first, and goes back only where it fits.
  hard = true; vector<int> gone;
  while (!clean) {
    int worst = -1, most = 0; for (int id = 0; id < M; id++) { stamp(id, -1); int c = conflicts(id, false); stamp(id, 1); if (c > most) { most = c; worst = id; } }
    if (worst < 0) break;
    stamp(worst, -1); R[worst] = Route(); R[worst].open = max<int>(1, nets[worst].pins.size() - 1); logRoute(worst); gone.push_back(worst);
  }
  if (!clean) fprintf(out, "clash 0\n");
  for (int id : gone) { R[id] = routeNet(id, false); stamp(id, 1); logRoute(id); }
  // Re-lay single nets where that is cheaper, then try small groups to close what is open and shorten the rest.
  auto price_ = [&](const Route &r) { return r.cost + 1e6 * r.open; };
  for (int pass = 0; pass < 2; pass++) for (int id : order) { stamp(id, -1); Route q = routeNet(id, false); if (price_(q) < price_(R[id]) - 1) { R[id] = q; logRoute(id); } stamp(id, 1); }
  fill(hist.begin(), hist.end(), 0); fill(vhist.begin(), vhist.end(), 0);
  double t1 = el(); long tries = 0, last = 0;
  auto worth = [&] { double s = 0; for (auto &r : R) s += price_(r); return s; };
  vector<Route> best = R; double least_ = worth();
  auto keepBest = [&] { double s = worth(); if (s < least_ - 1) { least_ = s; best = R; last = tries; } };
  while (el() < max(budget, t1 + 5)) {
    tries++; vector<int> open; for (int id = 0; id < M; id++) if (R[id].open > count_if(nets[id].pins.begin(), nets[id].pins.end(), [](int p) { return dead[p]; })) open.push_back(id);
    if (open.empty() && tries - last > 4000) break;
    if (!open.empty() && rng() % 3) {
      // Lay an open net as if nothing were in its way, rip up what is, and lay that again.
      int a = open[rng() % open.size()]; stamp(a, -1);
      hard = false; price = 15 << rng() % 5; Route q = routeNet(a, rng() % 2); hard = true;
      vector<int> S; int all = pressure(q); q.cost -= toll(q);
      if (q.open < R[a].open) for (int b = 0; b < M; b++) if (b != a && !R[b].paths.empty()) { stamp(b, -1); if (pressure(q) < all) S.push_back(b); stamp(b, 1); }
      if (q.open >= R[a].open || S.size() > 10) { stamp(a, 1); continue; }
      double was = price_(R[a]), now = price_(q), slack = el() < budget * .85 && rng() % 2 ? 1500 : -1; vector<Route> old; Route mine = R[a];
      for (int b : S) { stamp(b, -1); old.push_back(R[b]); was += price_(R[b]); }
      R[a] = q; stamp(a, 1); vector<int> T = S, done; shuffle(T.begin(), T.end(), rng); bool good = now <= was + slack;
      if (good) for (int b : T) { cap = was + slack - now; R[b] = routeNet(b, rng() % 2); stamp(b, 1); done.push_back(b); now += price_(R[b]); if (now > was + slack) { good = false; break; } }
      cap = 1e9;
      if (good) { logRoute(a); if (!S.empty()) { fprintf(out, "clash %zu", S.size()); for (int b : S) fprintf(out, " %d", b); fprintf(out, "\n"); } for (int b : T) logRoute(b); keepBest(); }
      else { for (int b : done) stamp(b, -1); stamp(a, -1); R[a] = mine; stamp(a, 1); for (size_t z = 0; z < S.size(); z++) { R[S[z]] = old[z]; stamp(S[z], 1); } }
      continue;
    }
    int a = !open.empty() && rng() % 3 ? open[rng() % open.size()] : rng() % M; int k = 1 + rng() % 5; vector<int> S{a};
    int c = pads[nets[a].pins[rng() % nets[a].pins.size()]].node; vector<pair<int, int>> near;
    // While something is open, now and then take a slightly longer layout to get out of a corner.
    double slack = !open.empty() && el() < budget * .85 && rng() % 3 == 0 ? 600 : -1;
    for (int b = 0; b < M; b++) if (b != a) { int d = INT_MAX; for (auto &q : R[b].paths) for (size_t z = 0; z < q.size(); z += 4) d = min(d, octile(q[z], c)); if (d < INT_MAX) near.push_back({d, b}); }
    sort(near.begin(), near.end()); for (int z = 0; z < k && z < (int)near.size(); z++) { int b = near[min<int>(near.size() - 1, z + rng() % 3)].second; if (find(S.begin(), S.end(), b) == S.end()) S.push_back(b); }
    vector<Route> old; double was = 0; for (int id : S) { stamp(id, -1); old.push_back(R[id]); was += price_(R[id]); }
    vector<int> T = S; if (open.empty() || rng() % 2) shuffle(T.begin(), T.end(), rng); double now = 0; vector<int> done; bool good = true;
    for (int id : T) { cap = was + slack - now; R[id] = routeNet(id, rng() % 2); stamp(id, 1); done.push_back(id); now += price_(R[id]); if (now > was + slack) { good = false; break; } }
    cap = 1e9;
    if (good) { for (int id : T) logRoute(id); keepBest(); }
    else { for (int id : done) stamp(id, -1); for (size_t z = 0; z < S.size(); z++) R[S[z]] = old[z]; for (int id : S) stamp(id, 1); }
  }
  // Go back to the best state it was in.
  if (worth() > least_ + 1) { vector<int> diff; for (int id = 0; id < M; id++) if (best[id].paths != R[id].paths) diff.push_back(id); for (int id : diff) stamp(id, -1); for (int id : diff) { R[id] = best[id]; stamp(id, 1); logRoute(id); } }
  double mm; int v, open; lengths(mm, v, open); int blocked = 0; for (u8 d : dead) blocked += d;
  fprintf(out, "walled %d", blocked); for (size_t i = 0; i < dead.size(); i++) if (dead[i]) fprintf(out, " %zu", i); fprintf(out, "\n");
  fprintf(out, "end %d %d %.3f %d %.1f\n", open, v, mm, it, el());
  printf("seed %d open %d (blocked pads %d) vias %d length %.1f rounds %d tries %ld %.0fs\n", seed, open, blocked, v, mm, it, tries, el());
  return 0;
}
