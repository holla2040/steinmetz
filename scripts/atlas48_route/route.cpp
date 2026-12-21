// Atlas-48 two-sided grid router. The internal layers are reserved for pours.
// Units: 1/8 mm. Input is the checked pin map from four.py, never native CAD.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <queue>
#include <random>
#include <string>
#include <vector>
using namespace std;
constexpr int W = 1041, H = 865, L = W * H, N = 2 * L;
constexpr double P = .125, via = .65, gap = .17;
constexpr int step[] = {1, 1 + W, W, W - 1, -1, -W - 1, -W, 1 - W};
int X(int i) { return i % W; }
int Y(int i) { return i % L / W; }
int flip(int i) { return i < L ? i + L : i - L; }
struct Pad {
  int p;
  bool thru;
};
struct Net {
  string name;
  double width;
  bool plane, analog;
  vector<Pad> pads;
};
vector<Net> nets(1);
struct Cell {
  // Nearest two owners, to allow copper of the same net to merge.
  int a = 0, b = 0;
  float da = 9, db = 9;
  void put(int id, float d) {
    if (id == a)
      da = min(da, d);
    else if (d < da) {
      b = a;
      db = da;
      a = id;
      da = d;
    } else if (d < db) {
      b = id;
      db = d;
    }
  }
  double dist(int id) const { return a == id ? db : da; }
};
Cell copper[N];
bool noVia[L], zone[L];
int owner[N], seen[N], cost[N], parent[N], direction[N], tick;
struct Records {
  vector<vector<int>> paths;
  vector<int> line, holes;
};
Records traces[128];
bool flexible = false;
int load[2][N], holeLoad[L], history[N], holeHistory[L], price;
vector<int> tt[2][2], tv[2], vv;
int kind(int id) { return nets[id].width > .21; }
void initMasks() {
  for (int x = -9; x <= 9; x++)
    for (int y = -9; y <= 9; y++) {
      double d = P * hypot(x, y);
      int delta = x + W * y;
      if (d < via + gap)
        vv.push_back(delta);
      for (int a = 0; a < 2; a++) {
        double r = .1 + .025 * a;
        if (d < r + gap + via / 2)
          tv[a].push_back(delta);
        for (int b = 0; b < 2; b++)
          if (d < r + gap + .1 + .025 * b)
            tt[a][b].push_back(delta);
      }
    }
}
void stamp(int id, int sign) {
  int a = kind(id);
  for (int i : traces[id].line) {
    for (int b = 0; b < 2; b++)
      for (int d : tt[a][b])
        load[b][i + d] += sign;
    for (int d : tv[a])
      holeLoad[i % L + d] += sign;
  }
  for (int i : traces[id].holes) {
    for (int b = 0; b < 2; b++)
      for (int d : tv[b]) {
        load[b][i + d] += sign;
        load[b][i + L + d] += sign;
      }
    for (int d : vv)
      holeLoad[i + d] += sign;
  }
}
int viaCost = 720, bend = 35;
void mark(int id, double x, double y, double a, double b, double radius,
          int layer, bool drill) {
  double r = radius + .8;
  for (int u = max(0, int((x - a - r) / P));
       u <= min(W - 1, int((x + a + r) / P)); ++u)
    for (int v = max(0, int((y - b - r) / P));
         v <= min(H - 1, int((y + b + r) / P)); ++v) {
      double d =
          hypot(max(0., abs(u * P - x) - a), max(0., abs(v * P - y) - b)) -
          radius;
      int i = u + W * v;
      if (layer != 1)
        copper[i].put(id, d);
      if (layer != 0)
        copper[i + L].put(id, d);
      if (drill && d < gap + via / 2)
        noVia[i] = true;
    }
}
bool legal(int p, int id, double radius) {
  int i = p % L;
  if (zone[i] && !nets[id].analog)
    return false;
  return copper[p].dist(id) >= (radius == .225 ? .155 : gap) + radius;
}
bool canVia(int i, int id) {
  if (noVia[i] || !legal(i, id, via / 2) || !legal(i + L, id, via / 2))
    return false;
  double x = X(i) * P, y = Y(i) * P;
  if (nets[id].name == "V3V3")
    return y < 65 && (x > 30 || (y > 25 && x > 9));
  if (nets[id].name == "V12")
    return y > 68 || (x < 28 && y < 23) || x < 7;
  return true;
}
struct Node {
  int f, g, i;
  bool operator<(const Node &v) const { return f == v.f ? g < v.g : f > v.f; }
};
int octile(int i, int j) {
  int x = abs(X(i) - X(j)), y = abs(Y(i) - Y(j));
  return 10 * max(x, y) + 4 * min(x, y);
}
// A plane stub ends on existing connected copper or a new through via.
vector<int> findRoute(int id, const vector<int> &tree, Pad goal) {
  ++tick;
  auto &net = nets[id];
  auto h = [&](int i) {
    if (net.plane)
      return 0;
    return octile(i, goal.p) + (goal.thru || i < L ? 0 : viaCost);
  };
  priority_queue<Node> q;
  for (int i : tree) {
    if (seen[i] == tick || !legal(i, id, net.width / 2))
      continue;
    q.push({h(i), 0, i});
    seen[i] = tick;
    cost[i] = 0;
    parent[i] = -1;
    direction[i] = -1;
  }
  int best = 1000000000, end = -1;
  bool drill = false;
  while (!q.empty()) {
    auto [f, g, i] = q.top();
    q.pop();
    if (g != cost[i])
      continue;
    if (f >= best)
      break;
    if (net.plane) {
      if (owner[i] == id) {
        end = i;
        drill = false;
        break;
      }
      if (g + 160 < best && canVia(i, id)) {
        best = g + 160;
        end = i;
        drill = true;
      }
      if (g > 800)
        break;
    } else if (i % L == goal.p && (goal.thru || i < L)) {
      end = i;
      break;
    }
    for (int k = 0; k < (net.plane ? 8 : 9); ++k) {
      int j, ng = g;
      if (k == 8) {
        if (direction[i] == 8 || !canVia(i % L, id))
          continue;
        j = flip(i);
        ng += viaCost;
        if (flexible) {
          bool used = false;
          for (int v : traces[id].holes)
            if (octile(v, i) < 75)
              used = true;
          if (used)
            continue;
          ng += holeHistory[i % L] + (holeLoad[i % L] ? price * 9 : 0);
        }
      } else {
        j = i + step[k];
        if (!legal(j, id, net.width / 2))
          continue;
        ng += k % 2 ? 14 : 10;
        if (flexible)
          ng += history[j] + (load[kind(id)][j] ? price : 0);
        int prev = direction[i];
        if (prev >= 0 && prev < 8 && prev != k) {
          int t = abs(k - prev);
          ng += bend * (t == 1 || t == 7 ? 1 : 4);
        }
      }
      if (seen[j] == tick && ng >= cost[j])
        continue;
      seen[j] = tick;
      cost[j] = ng;
      parent[j] = i;
      direction[j] = k;
      q.push({ng + h(j), ng, j});
    }
  }
  vector<int> path;
  if (drill)
    path.push_back(end + L);
  for (int i = end; i >= 0; i = parent[i])
    path.push_back(i);
  return path;
}
void commit(int id, vector<int> const &path) {
  if (flexible) {
    auto &r = traces[id];
    r.paths.push_back(path);
    for (int k = 0; k < int(path.size()); k++) {
      int i = path[k];
      r.line.push_back(i);
      if (k && abs(i - path[k - 1]) == L)
        r.holes.push_back(i % L);
    }
    return;
  }
  cout << nets[id].name << " " << nets[id].width;
  for (int k = 0; k < int(path.size()); ++k) {
    int i = path[k];
    owner[i] = id;
    bool hole = k && abs(i - path[k - 1]) == L;
    mark(id, X(i) * P, Y(i) * P, 0, 0, hole ? via / 2 : nets[id].width / 2,
         hole ? 2 : i / L, hole);
    if (k == 0 || k + 1 == int(path.size()) ||
        i - path[k - 1] != path[k + 1] - i)
      cout << " " << X(i) << "," << Y(i) << "," << i / L;
  }
  cout << "\n";
}
bool route(int id) {
  Net &n = nets[id];
  vector<Pad> left = n.pads;
  if (n.plane) {
    for (auto p : left)
      if (p.thru)
        owner[p.p] = id;
    for (auto p : left)
      if (!p.thru) {
        auto path = findRoute(id, {p.p}, p);
        if (path.empty()) {
          cerr << n.name << " at " << X(p.p) * P << "," << Y(p.p) * P << "\n";
          return false;
        }
        commit(id, path);
      }
    return true;
  }
  vector<int> tree;
  auto attach = [&](Pad p) {
    tree.push_back(p.p);
    if (p.thru)
      tree.push_back(p.p + L);
  };
  attach(left.front());
  left.erase(left.begin());
  while (!left.empty()) {
    int j = 0, d = 100000000;
    for (int k = 0; k < int(left.size()); ++k)
      for (int i : tree) {
        int t = octile(i, left[k].p);
        if (t < d) {
          j = k;
          d = t;
        }
      }
    auto path = findRoute(id, tree, left[j]);
    if (path.empty()) {
      cerr << n.name << " at " << X(left[j].p) * P << "," << Y(left[j].p) * P
           << "\n";
      return false;
    }
    commit(id, path);
    tree.insert(tree.end(), path.begin(), path.end());
    attach(left[j]);
    left.erase(left.begin() + j);
  }
  return true;
}
int main(int argc, char **argv) {
  if (argc > 1)
    viaCost = stoi(argv[1]);
  if (argc > 2)
    bend = stoi(argv[2]);
  for (int i = 0; i < L; ++i) {
    double x = X(i) * P, y = Y(i) * P;
    zone[i] = x > 8.5 && x < 44.5 && y > 36.5 && y < 57.5;
    if (x < 1 || x > 129 || y < 1 || y > 107)
      copper[i].put(-1, 0), copper[i + L].put(-1, 0);
  }
  for (double x : {4., 126.})
    for (double y : {4., 104.})
      mark(-1, x, y, 0, 0, 2.8, 2, true);
  mark(-1, 15.5, 61.5, 8.5, 2.5, .15, 2, true);
  string name;
  int count;
  double width;
  bool preset[128] = {};
  while (cin >> name >> width >> count) {
    int id = nets.size();
    if (id >= 128 || count < 1)
      return 2;
    bool plane = name == "GND" || name == "V3V3" || name == "V12";
    bool analog = name == "GND" || name.substr(0, 3) == "AIN" ||
                  (name.substr(0, 3) == "ADC" && name != "ADC_RDY");
    nets.push_back({name, width, plane, analog, {}});
    for (int k = 0; k < count; ++k) {
      double x, y, w, h;
      int thru, escape;
      if (!(cin >> x >> y >> w >> h >> thru >> escape) || x < 2 || y < 2 ||
          x > 128 || y > 106)
        return 2;
      int i = lround(x / P) + W * lround(y / P);
      if ((w == .28 || h == .28) && width > .4) {
        // Stagger power and ground launches to opposite ends of narrow pads.
        int side = escape == 2 ? W : escape == -2 ? -W : escape;
        if (!side)
          side = x < 48 ? -1 : 1;
        if (name == "GND")
          side = -side;
        i += side * ((w == 1.2) ? 6 : 7);
      } else if (escape) {
        // Straight escapes prevent other tracks and holes from trapping
        // fine-pitch pads.
        int side = escape == 2 ? W : escape == -2 ? -W : escape;
        int j = i + side * (w == .28 || w > 1.3 ? 13 : 11);

        for (int q = i; q != j; q += side)
          mark(id, X(q) * P, Y(q) * P, 0, 0, 0.055, 0, false);
        // flexible entry from either side
      }
      nets.back().pads.push_back({i, bool(thru)});
      mark(id, x, y, w / 2, h / 2, 0, thru ? 2 : 0, true);
    }
    int nodes;
    if (!(cin >> nodes))
      return 2;
    if (nodes) {
      vector<int> path;
      for (int k = 0; k < nodes; k++) {
        double x, y;
        if (!(cin >> x >> y) || x < 1 || x > 129 || y < 1 || y > 107)
          return 2;
        int end = lround(x / P) + W * lround(y / P);
        if (!path.empty()) {
          int i = path.back(), dx = X(end) - X(i), dy = Y(end) - Y(i);
          int steps = max(abs(dx), abs(dy));
          if (!steps || (dx && dy && abs(dx) != abs(dy)))
            return 2;
          int advance = (end - i) / steps;
          for (int j = i + advance; j != end; j += advance)
            path.push_back(j);
        }
        path.push_back(end);
      }
      commit(id, path);
      preset[id] = true;
    }
  }
  int fails = 0;
  vector<int> ids;
  initMasks();
  for (int i = 1; i < int(nets.size()); ++i) {
    if (preset[i])
      continue;
    auto &n = nets[i];
    if (n.plane || n.width > .25 || n.name == "DM" || n.name == "DP" ||
        n.name == "USB_DP" || n.name == "USB_DM") {
      if (!route(i))
        ++fails;
    } else
      ids.push_back(i);
  }
  if (fails)
    return 1;
  flexible = true;
  bool again[128] = {};
  for (int id : ids)
    again[id] = true;
  for (int iter = 0; iter < 100; iter++) {
    price = min(1500, 35 + iter * 13);
    for (int id : ids)
      if (again[id] || iter == 1) {
        stamp(id, -1);
        traces[id] = Records{};
        if (!route(id))
          return 1;
        stamp(id, 1);
      }
    int conflicts = 0;
    for (int id : ids) {
      stamp(id, -1);
      again[id] = false;
      for (int i : traces[id].line)
        if (load[kind(id)][i]) {
          history[i] += 30;
          again[id] = true;
        }
      for (int i : traces[id].holes)
        if (holeLoad[i]) {
          holeHistory[i] += 200;
          again[id] = true;
        }
      stamp(id, 1);
      if (again[id])
        conflicts++;
    }
    if (!conflicts) {
      flexible = false;
      for (int id : ids)
        for (auto &p : traces[id].paths)
          commit(id, p);
      return 0;
    }
    reverse(ids.begin(), ids.end());
  }
  for (int id : ids)
    if (again[id])
      cerr << "conflict " << nets[id].name << "\n";
  return 1;
}
