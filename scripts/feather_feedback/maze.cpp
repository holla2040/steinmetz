// Two-layer negotiated congestion experiment for the Feather rev B fixture.
// Units are mm. The grid admits parallel 8 mil tracks at a 4-step pitch.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <numeric>
#include <queue>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;

constexpr double pitch = 0.102, trace = 0.2032, gap = 0.2032, via = 0.8001;
constexpr int W = 500, H = 226, L = W * H, N = 2 * L;
constexpr int dx[] = {1, 1, 0, -1, -1, -1, 0, 1};
constexpr int dy[] = {0, 1, 1, 1, 0, -1, -1, -1};
int X(int i) { return i % W; }
int Y(int i) { return i % L / W; }
int flip(int i) { return i < L ? i + L : i - L; }

struct Pad {
    int point, mask;
};
struct Net {
    string name;
    vector<Pad> pads;
    vector<vector<int>> paths;
    vector<int> tracks, vias;
    int missing = 0;
};
vector<Net> nets(1);
int allowed[N], occupied[N], viaOccupied[L], historyCost[N], viaHistory[L];
bool noVia[L];
vector<int> tt, tv, vv;

void grid() {
    for (int i = 0; i < L; i++) {
        double x = X(i) * pitch, y = Y(i) * pitch;
        double edge = 2.54 - hypot(max(0., abs(x - 25.4) - 22.86), max(0., abs(y - 11.43) - 8.89));
        if (abs(y - 11.43) < 3.1)
            edge = min(edge, x - .508);
        if (edge < .254 + trace / 2)
            allowed[i] = allowed[i + L] = -1;
        if (edge < .254 + via / 2)
            noVia[i] = true;
    }
    map<string, int> ids{{"-", -1}};
    string name;
    int mask;
    double x, y, a, b, r;
    while (cin >> name >> mask >> x >> y >> a >> b >> r) {
        if (!(x >= 0 && x <= 50.8 && y >= 0 && y <= 22.86 && (mask == 1 || mask == 3)))
            throw invalid_argument("Invalid Feather obstacle");
        if (name != "-" && !(x >= .5 && x <= 50.3 && y >= .5 && y <= 22.36))
            throw invalid_argument("Pad too close to grid boundary");
        if (!ids.count(name)) {
            ids[name] = nets.size();
            nets.emplace_back();
            nets.back().name = name;
        }
        int id = ids[name];
        if (id > 0)
            nets[id].pads.push_back({int(round(x / pitch)) + W * int(round(y / pitch)), mask});
        for (int i = 0; i < L; i++) {
            double d =
                hypot(max(0., abs(X(i) * pitch - x) - a), max(0., abs(Y(i) * pitch - y) - b)) - r;
            if (d < gap + via / 2 + .001)
                noVia[i] = true;
            if (d < gap + trace / 2 + .003)
                for (int j : {i, i + L})
                    if (mask & (1 + j / L)) {
                        if (!allowed[j])
                            allowed[j] = id;
                        else if (allowed[j] != id)
                            allowed[j] = -1;
                    }
        }
    }
    if (!cin.eof() || nets.size() != 38)
        throw invalid_argument("Expected 37 multi-contact Feather nets");
    for (int x = -10; x <= 10; x++)
        for (int y = -10; y <= 10; y++) {
            double d = pitch * hypot(x, y);
            if (d < gap + trace)
                tt.push_back(x + W * y);
            if (d < gap + (trace + via) / 2)
                tv.push_back(x + W * y);
            if (d < gap + via)
                vv.push_back(x + W * y);
        }
}

// Dilate the committed copper by the clearance required by each object.
void stamp(Net &n, int sign) {
    for (int i : n.tracks) {
        for (int d : tt)
            occupied[i + d] += sign;
        for (int d : tv)
            if (unsigned(i % L + d) < L)
                viaOccupied[i % L + d] += sign;
    }
    for (int i : n.vias) {
        for (int d : tv) {
            occupied[i + d] += sign;
            occupied[i + L + d] += sign;
        }
        for (int d : vv)
            if (unsigned(i + d) < L)
                viaOccupied[i + d] += sign;
    }
}
struct Step {
    int f, g, i;
    bool operator<(const Step &b) const { return f == b.f ? g < b.g : f > b.f; }
};
int distCost[N], parentPoint[N], lastDir[N], seen[N], tick;
int bend = 26, viaCost = 350;

vector<int> findPath(int id, const vector<int> &tree, Pad goal, int penalty) {
    ++tick;
    auto estimate = [&](int i) {
        int x = abs(X(i) - X(goal.point)), y = abs(Y(i) - Y(goal.point));
        return 10 * max(x, y) + 4 * min(x, y) + (goal.mask & (1 + i / L) ? 0 : viaCost);
    };
    priority_queue<Step> q;
    for (int i : tree) {
        if (seen[i] == tick)
            continue;
        seen[i] = tick;
        distCost[i] = 0;
        parentPoint[i] = -1;
        lastDir[i] = -1;
        q.push({estimate(i), 0, i});
    }
    while (!q.empty()) {
        auto [f, g, i] = q.top();
        q.pop();
        if (distCost[i] != g)
            continue;
        if (i % L == goal.point && (goal.mask & (1 + i / L))) {
            vector<int> path;
            for (int j = i; j >= 0; j = parentPoint[j])
                path.push_back(j);
            return path;
        }
        for (int k = 0; k <= 8; k++) {
            int j, cost = g;
            if (k == 8) {
                int v = i % L;
                if (noVia[v] || lastDir[i] == 8)
                    continue;
                if (penalty >= 100000 && viaOccupied[v])
                    continue;
                j = flip(i);
                cost += viaCost + viaHistory[v] + (viaOccupied[v] ? penalty * 11 : 0);
            } else {
                j = i + dx[k] + dy[k] * W;
                if (allowed[j] && allowed[j] != id)
                    continue;
                if (penalty >= 100000 && occupied[j])
                    continue;
                cost += (k % 2 ? 14 : 10);
                if (lastDir[i] >= 0 && lastDir[i] < 8 && k != lastDir[i]) {
                    int turn = abs(k - lastDir[i]);
                    cost += bend * (turn == 1 || turn == 7 ? 1 : 3);
                }
            }
            cost += historyCost[j] + (occupied[j] ? penalty : 0);
            if (seen[j] == tick && distCost[j] <= cost)
                continue;
            distCost[j] = cost;
            parentPoint[j] = i;
            lastDir[j] = k;
            seen[j] = tick;
            q.push({cost + estimate(j), cost, j});
        }
    }
    return {};
}

void route(int id, int penalty) {
    auto &n = nets[id];
    n.paths.clear();
    n.tracks.clear();
    n.vias.clear();
    n.missing = 0;
    vector<Pad> left = n.pads;
    vector<int> tree;
    auto attach = [&](Pad p) {
        for (int i : {p.point, p.point + L})
            if (p.mask & (1 + i / L))
                tree.push_back(i);
    };
    attach(left[0]);
    left.erase(left.begin());
    vector<int> blocked;
    while (!left.empty()) {
        int best = 1e9, next = 0;
        for (int k = 0; k < int(left.size()); k++)
            for (int i : tree) {
                int j = left[k].point;
                int dx = X(i) - X(j), dy = Y(i) - Y(j);
                int score = dx * dx + dy * dy;
                if (score < best) {
                    best = score;
                    next = k;
                }
            }
        Pad p = left[next];
        left.erase(left.begin() + next);
        auto path = findPath(id, tree, p, penalty);
        if (path.empty()) {
            n.missing++;
            continue;
        }
        attach(p);
        for (int k = 0; k < int(path.size()); k++) {
            int i = path[k];
            tree.push_back(i);
            n.tracks.push_back(i);
            if (k && path[k - 1] == flip(i)) {
                n.vias.push_back(i % L);
                for (int d : vv) {
                    int j = i % L + d;
                    if (unsigned(j) < L && !noVia[j]) {
                        noVia[j] = true;
                        blocked.push_back(j);
                    }
                }
            }
        }
        n.paths.push_back(move(path));
    }
    for (int i : blocked)
        noVia[i] = false;
}

int conflicts(Net &n, int increment) {
    int count = 0;
    for (int i : n.tracks)
        if (occupied[i]) {
            count++;
            historyCost[i] += increment;
            if (increment > 0)
                for (int d : tt)
                    historyCost[i + d] += increment / 6;
        }
    for (int i : n.vias)
        if (viaOccupied[i]) {
            count += 6;
            viaHistory[i] += increment * 6;
            if (increment > 0)
                for (int d : tv)
                    if (unsigned(i + d) < L) {
                        viaHistory[i + d] += increment * 2;
                        historyCost[i + d] += increment / 3;
                        historyCost[i + d + L] += increment / 3;
                    }
        }
    return count;
}

void output(const Net &n) {
    for (const auto &path : n.paths) {
        cout << n.name;
        for (int k = 0; k < int(path.size()); k++) {
            if (k && k + 1 < int(path.size()) && path[k - 1] + path[k + 1] == 2 * path[k])
                continue;
            int i = path[k];
            cout << ' ' << X(i) * pitch << ' ' << Y(i) * pitch << ' ' << (i < L ? 1 : 16);
        }
        cout << '\n';
    }
}

int main(int argc, char **argv) {
    int rounds = argc > 1 ? stoi(argv[1]) : 80;
    mt19937 rng(argc > 2 ? stoi(argv[2]) : 42);
    if (argc > 3)
        viaCost = stoi(argv[3]);
    if (rounds < 1 || rounds > 2000 || viaCost < 1 || viaCost > 10000)
        throw invalid_argument("Invalid pass limit or via cost");
    grid();
    vector<int> order(nets.size() - 1);
    iota(order.begin(), order.end(), 1);
    vector<Net> best;
    int bestCost = 1e9;
    for (int round = 0; round < rounds; round++) {
        shuffle(order.begin(), order.end(), rng);
        int penalty = min(3000, 15 + round * 7);
        for (int id : order) {
            Net &n = nets[id];
            stamp(n, -1);
            if (round < 3 || (round % 25 == 0 && round < 160) || n.missing || conflicts(n, 0))
                route(id, penalty);
            stamp(n, 1);
        }
        int count = 0, failed = 0, vias = 0;
        for (int id : order) {
            Net &n = nets[id];
            stamp(n, -1);
            int bad = conflicts(n, 16 + round / 5);
            stamp(n, 1);
            if (n.missing && round == 0)
                cerr << "unreachable " << n.name << " " << n.missing << '\n';
            count += bad;
            failed += n.missing;
            vias += n.vias.size();
        }
        cerr << round << " conflicts=" << count << " missing=" << failed << " vias=" << vias
             << '\n';
        int cost = count + failed * 1000;
        if (cost < bestCost) {
            best = nets;
            bestCost = cost;
        }
        if (!count)
            break;
    }
    nets = best;
    fill_n(occupied, N, 0);
    fill_n(viaOccupied, L, 0);
    for (auto &n : nets)
        stamp(n, 1);
    // Re-route each whole tree against fixed neighbours with history disabled.
    if (!bestCost) {
        fill_n(historyCost, N, 0);
        fill_n(viaHistory, L, 0);
        bend = 32;
        viaCost = 490;
        auto quality = [](const Net &n) {
            int score = viaCost * n.vias.size();
            for (auto &p : n.paths)
                for (size_t k = 1; k < p.size(); k++) {
                    int step = abs(p[k] - p[k - 1]);
                    if (step == L)
                        continue;
                    score += step == 1 || step == W ? 10 : 14;
                    if (k >= 2 && p[k - 1] - p[k - 2] != p[k] - p[k - 1])
                        score += bend;
                }
            return score;
        };
        for (int pass = 0; pass < 5; pass++) {
            shuffle(order.begin(), order.end(), rng);
            bool improved = false;
            for (int id : order) {
                auto &n = nets[id];
                Net old = n;
                stamp(n, -1);
                route(id, 100000);
                if (n.missing || conflicts(n, 0) || quality(n) >= quality(old))
                    n = move(old);
                else
                    improved = true;
                stamp(n, 1);
            }
            if (!improved)
                break;
        }
    }

    // No partial route is accepted for the automated replay.
    if (bestCost) {
        cerr << "Unresolved grid conflicts or missing paths\n";
        return 2;
    }
    fill_n(occupied, N, 0);
    fill_n(viaOccupied, L, 0);
    for (int id : order) {
        Net &n = nets[id];
        if (conflicts(n, 0))
            return 2;
        output(n);
        stamp(n, 1);
    }
}
