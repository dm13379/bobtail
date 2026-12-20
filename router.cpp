// KiCad geometry is rasterized on a 50 um grid. Distances and widths are in um.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <queue>
#include <string>
#include <vector>
using namespace std;

constexpr int W = 2001, H = 1601, plane = W * H, pitch = 50;
int x(int i) { return i % W; }
int y(int i) { return i % plane / W; }
int flip(int i) { return i < plane ? i + plane : i - plane; }
int octile(int a, int b) {
    int dx = abs(x(a) - x(b)), dy = abs(y(a) - y(b));
    return 10 * max(dx, dy) + 4 * min(dx, dy);
}

struct Clearance {
    // Only the two nearest different nets matter, since the current net can overlap itself.
    int first = -1, second = -1;
    short near1 = 1700, near2 = 1700;
    void put(int id, int d) {
        if (d >= near2)
            return;
        if (first == id) {
            near1 = min<int>(near1, d);
            return;
        }
        if (d < near1) {
            near2 = near1;
            second = first;
            near1 = d;
            first = id;
        } else {
            near2 = d;
            second = id;
        }
    }
    int gap(int id) const { return first == id ? near2 : near1; }
};
vector<Clearance> copper(plane * 3);
vector<bool> noVia(plane), inPad(plane);
vector<int> tree(plane * 3), paired(plane * 3, -1);
vector<bool> reference(plane);

// A box with rounded ends covers circles, ovals, rectangular pads and hole keepouts.
void obstacle(int id, int mask, double cx, double cy, double hx, double hy, double r, bool pad) {
    double reach = r + 1700;
    for (int j = max(0, int((cy - hy - reach) / pitch)); j <= min(H - 1, int((cy + hy + reach) / pitch));
         ++j) {
        double dy = max(0., abs(j * pitch - cy) - hy);
        for (int i = max(0, int((cx - hx - reach) / pitch)); i <= min(W - 1, int((cx + hx + reach) / pitch));
             ++i) {
            double dx = max(0., abs(i * pitch - cx) - hx);
            int d = int(sqrt(dx * dx + dy * dy) - r), k = i + j * W;
            if (mask & 1)
                copper[k].put(id, d);
            if (mask & 2)
                copper[k + plane].put(id, d);
            if (mask == 3 || mask == 4)
                copper[k + 2 * plane].put(id, d);
            if (mask != 4 && d < 325) {
                if (pad)
                    noVia[k] = true;
                else
                    inPad[k] = true;
            }
        }
    }
}

struct Net {
    string name;
    vector<int> pads;
    int width = 100, priority = 5, mate = -1;
    void classify() {
        auto has = [&](string s) { return name.find(s) != string::npos; };
        if (name == "GND")
            priority = 2, width = 250;
        else if (has("TX") || has("RX") || has("_D_P") || has("_D_N"))
            priority = 1, width = 210;
        else if (name == "VIN24" || has("DC_"))
            priority = 3, width = 3000;
        else if (name == "SW5")
            priority = 0, width = 2500;
        else if (name == "+5V")
            priority = 3, width = 2500;
        else if (name == "SW33" || name == "SW12")
            priority = 0, width = 600;
        else if ((has("VBUS") && !has("ADC") && !has("EN") && !has("SENSE") && !has("HOST")) || has("_SW") ||
                 has("_VOUT") || has("VIN_") || (has("PD") && (has("_OUT") || has("_IN") || has("_FUSED"))))
            priority = 0, width = 1500;
        else if (name == "+1V2" || name == "+3V3")
            priority = 4, width = 600;
        else if (has("XTAL") || has("_XI") || has("_XO"))
            priority = 0;
    }
};
map<int, Net> nets;
struct Edge {
    int id, a, b, length;
};
vector<Edge> connections() {
    vector<Edge> edges;
    for (auto &[id, n] : nets) {
        auto pads = n.pads;
        if (n.name == "GND") {
            for (int p : pads)
                if (tree[p] != id)
                    edges.push_back({id, p, -1, 0});
            continue;
        }
        // Build a Prim tree before prioritizing short connections across nets.
        for (int i = 1; i < int(pads.size()); ++i) {
            int best = INT_MAX, u = 0, v = i;
            for (int j = 0; j < i; ++j)
                for (int k = i; k < int(pads.size()); ++k) {
                    int d = octile(pads[j], pads[k]);
                    if (d < best)
                        best = d, u = j, v = k;
                }
            swap(pads[i], pads[v]);
            edges.push_back({id, pads[i], pads[u], best});
        }
    }
    stable_sort(edges.begin(), edges.end(), [](Edge a, Edge b) {
        auto &m = nets[a.id];
        auto &n = nets[b.id];
        if (m.priority != n.priority)
            return m.priority < n.priority;
        if (m.priority == 1)
            return min(a.id, m.mate) < min(b.id, n.mate);
        return a.length < b.length;
    });
    return edges;
}

struct Visit {
    int mark = 0, cost = 0, prev = -1;
};
vector<Visit> visited(3 * plane);
struct Node {
    int p, cost, estimate;
    bool operator<(const Node &o) const {
        return estimate == o.estimate ? cost < o.cost : estimate > o.estimate;
    }
};
int maxWidth(int i, int id) {
    // Reserve an extra 5 um against chord error between diagonal samples.
    return 2 * (copper[i].gap(id) - 105);
}
bool viaOK(int p, int id) {
    p %= plane;
    return !noVia[p] && maxWidth(p, id) >= 350 && maxWidth(p + plane, id) >= 350 &&
           maxWidth(p + 2 * plane, id) >= 400;
}

// Track count and the first two moments of the net IDs. With nonnegative
// occupancy, both moments match the query exactly iff all occupants are that net.
struct Use {
    int n = 0, s = 0, q = 0;
    void add(int id, int k) {
        n += k;
        s += id * k;
        q += id * id * k;
    }
    bool conflict(int id) const { return n && (s != n * id || q != s * id); }
};
struct Cell {
    Use line, via;
    int history = 0;
};
vector<Cell> grid(plane * 3);
vector<int> vh(plane), holes(plane), bottom(plane), innerTrace(plane);
vector<Use> margins(plane * 3);
int price = 10;
bool crossVia(int p, int id) {
    int a = p % plane;
    return holes[a] || grid[a].via.conflict(id) || grid[a + plane].via.conflict(id) ||
           grid[a + 2 * plane].via.conflict(id);
}
// k=+1 reserves a candidate, k=-1 removes it for a new search.
// Squared grid distances include a 100 um trace or 350 um via, copper
// clearance and the extra drill clearance on the inner routing layer.
void apply(const vector<int> &line, int id, int k) {
    int prev = -1;
    for (int p : line) {
        bool via = prev >= 0 && abs(p - prev) >= plane;
        int r = via ? 10 : 8;
        bool fast = nets[id].priority == 1;
        bool power = nets[id].width >= 600;
        int margin = fast    ? 38
                     : power ? min(400, (nets[id].width / 100 + 3) * (nets[id].width / 100 + 3))
                             : 0;
        if (!via && (p >= 2 * plane || (fast && p >= plane)))
            r = 14;
        if (!via && power)
            r = max(r, min(20, nets[id].width / 100 + 3));
        for (int j = -r; j <= r; j++)
            for (int i = -r; i <= r; i++) {
                int d = i * i + j * j;
                if (d > r * r || y(p) + j < 0 || y(p) + j >= H || x(p) + i < 0 || x(p) + i >= W)
                    continue;
                int a = p + i + j * W;
                if (via) {
                    if (d < 68)
                        holes[a % plane] += k;
                    for (int b = a % plane; b < 3 * plane; b += plane) {
                        if (d <= (b >= 2 * plane ? 50 : 44))
                            grid[b].line.add(id, k);
                        if (d <= 90)
                            grid[b].via.add(id, k);
                    }
                } else {
                    if (d <= 196 && p >= 2 * plane)
                        innerTrace[a % plane] += k;
                    if (d <= 196 && p >= plane && p < 2 * plane && fast)
                        bottom[a % plane] += k;
                    if (margin && d <= margin)
                        margins[a].add(id, k);
                    if (d <= 17)
                        grid[a].line.add(id, k);
                    if (d <= (a >= 2 * plane ? 50 : 44))
                        grid[a].via.add(id, k);
                }
            }
        prev = p;
    }
}
// History survives removal so subsequent searches avoid congested corridors.
int clashes(const vector<int> &line, int id, bool mark) {
    int sum = 0, last = -1;
    vector<int> vias;
    for (int p : line) {
        if (grid[p].line.conflict(id)) {
            sum++;
            if (mark)
                for (int j = -2; j <= 2; j++)
                    for (int k = -2; k <= 2; k++)
                        grid[p + j * W + k].history += 12;
        }
        if (last >= 0 && abs(last - p) >= plane) {
            bool conflict = crossVia(p, id);
            for (int a : vias)
                if ((x(a) - x(p)) * (x(a) - x(p)) + (y(a) - y(p)) * (y(a) - y(p)) < 64)
                    conflict = true;
            vias.push_back(p);
            if (!conflict) {
                last = p;
                continue;
            }
            sum++;
            if (mark)
                for (int j = -3; j <= 3; j++)
                    for (int k = -3; k <= 3; k++)
                        vh[p % plane + j * W + k] += 320;
        }
        last = p;
    }
    return sum;
}
vector<int> path(Edge e, int minimum, bool inner = false) {
    static int sequence = 0;
    ++sequence;
    const auto &net = nets[e.id];
    const bool ground = e.b < 0;
    int target = net.width;
    priority_queue<Node> q[2];
    int side = 0;
    int bestJoin = INT_MAX;
    vector<int> join;
    int visitedCount = 0;
    auto push = [&](int p, int cost, int prev) {
        auto &v = visited[p];
        int mark = side ? -sequence : sequence;
        if (v.mark == -mark) {
            if (v.cost + cost < bestJoin) {
                bestJoin = v.cost + cost;
                join.clear();
                for (int k = p; k != -1; k = visited[k].prev)
                    join.push_back(k);
                reverse(join.begin(), join.end());
                for (int k = prev; k != -1; k = visited[k].prev)
                    join.push_back(k);
            }
            return;
        }
        if (v.mark == mark && v.cost <= cost)
            return;
        v = {mark, cost, prev};
        int h = ground ? 0 : octile(p, side ? e.a : e.b) * 17 / 10;
        q[side].push({p, cost, cost + h});
    };
    if (maxWidth(e.a, e.id) < minimum || (!ground && maxWidth(e.b, e.id) < minimum))
        return {};
    push(e.a, 0, -1);
    if (!ground) {
        side = 1;
        push(e.b, 0, -1);
    }
    // Alternate frontiers so a trapped destination does not cause a board-wide search.
    while (!q[0].empty() && (ground || !q[1].empty())) {
        if (!ground)
            side ^= 1;
        auto [p, cost, score] = q[side].top();
        q[side].pop();
        int prev = visited[p].prev;
        if (visited[p].cost != cost)
            continue;
        if (++visitedCount > 1500000)
            return join;
        if (ground && (tree[p] == e.id || (viaOK(p, e.id) && !crossVia(p, e.id) && !vh[p % plane]))) {
            vector<int> line;
            if (ground && tree[p] != e.id)
                line.push_back(flip(p));
            while (p != -1) {
                line.push_back(p);
                p = visited[p].prev;
            }
            return line;
        }
        for (int step : {-W, W, -1, 1, -W - 1, -W + 1, W - 1, W + 1}) {
            int t = p + step;
            if (t == prev)
                continue;
            if (t >= 2 * plane && reference[t % plane])
                continue;
            int width = maxWidth(t, e.id);
            if (width < minimum)
                continue;
            int extra = (prev != -1 && p - prev != step) ? 18 : 0;
            extra += grid[t].history + (grid[t].line.conflict(e.id) ? price : 0);
            if (t >= 2 * plane)
                extra += 3 + (bottom[t % plane] ? 60 : 0);
            if (t >= plane && t < 2 * plane && net.priority == 1 && innerTrace[t % plane])
                extra += 60;
            if (margins[t].conflict(e.id))
                extra += 10;
            if (width < target)
                extra += 20 * (target - width) / target + 2;
            if (net.mate > 0 && paired[t] != net.mate)
                extra += 6;
            push(t, cost + extra + ((abs(step) == 1 || abs(step) == W) ? 10 : 14), p);
        }
        if (!ground && viaOK(p, e.id)) {
            int change = cost + vh[p % plane] + (crossVia(p, e.id) ? price * 12 : 0) +
                         (net.priority == 1 ? 1300 : 540) + (inPad[p % plane] ? 300 : 0);
            for (int t = p % plane; t < (inner ? 3 : 2) * plane; t += plane)
                if (t != p && (t < 2 * plane || !reference[t % plane]))
                    push(t, change + grid[t].history + (grid[t].line.conflict(e.id) ? price : 0), p);
        }
        if (!join.empty() && (price < 380 || score >= bestJoin * 9 / 10))
            return join;
    }
    return join;
}

void emit(int id, int layer, int a, int b, int width) {
    cout << id << ' ' << layer << ' ' << x(a) << ' ' << y(a) << ' ' << x(b) << ' ' << y(b) << ' ' << width
         << '\n';
}
void draw(int id, const vector<int> &line) {
    const auto &net = nets[id];
    for (size_t i = 1; i < line.size();) {
        int a = line[i - 1], b = line[i], step = b - a;
        if (abs(step) >= plane) {
            emit(id, 2, a, b, 350);
            obstacle(id, 3, x(a) * pitch, y(a) * pitch, 0, 0, 175, true);
            obstacle(id, 4, x(a) * pitch, y(a) * pitch, 0, 0, 200, false);
            tree[a] = tree[b] = id;
            ++i;
            continue;
        }
        auto choose = [&](int p) {
            int limit = min(maxWidth(p, id), maxWidth(p - step, id));
            if (limit >= net.width)
                return net.width;
            for (int w : {2000, 1500, 1000, 750, 500, 350, 250, 200, 150})
                if (limit >= w)
                    return w;
            return 100;
        };
        int width = choose(b);
        size_t start = i - 1;
        while (++i < line.size() && line[i] - line[i - 1] == step && choose(line[i]) == width)
            b = line[i];
        emit(id, a >= 2 * plane ? 3 : a / plane, a, b, width);
        for (size_t j = start; j < i; ++j) {
            int p = line[j];
            tree[p] = id;
            int r = width / 2 + 1700;
            for (int dy = -r / pitch; dy <= r / pitch; ++dy) {
                if (y(p) + dy < 0 || y(p) + dy >= H)
                    continue;
                for (int dx = max(-x(p), -r / pitch); dx <= min(W - 1 - x(p), r / pitch); ++dx) {
                    int k = p + dx + dy * W;
                    double d = pitch * sqrt(double(dx * dx + dy * dy));
                    if (d > r)
                        continue;
                    copper[k].put(id, int(d) - width / 2 - 3);
                    if (net.priority == 1 && p / plane == 1 && d <= 700)
                        reference[k % plane] = true;
                    if (net.mate > 0 && d <= 390)
                        paired[k] = id;
                }
            }
        }
    }
}
int main() {
    int count, id, mask, oval;
    cin >> count;
    map<string, int> ids;
    while (count--) {
        string name;
        cin >> id >> name;
        ids[name] = id;
        nets[id].name = name;
        nets[id].classify();
    }
    for (auto &[key, n] : nets)
        if (n.priority == 1) {
            string other = n.name;
            if (other.back() == 'P' || other.back() == 'N') {
                other.back() = other.back() == 'N' ? 'P' : 'N';
                if (ids.count(other))
                    n.mate = ids[other];
            }
        }
    for (int p = 0; p < 3 * plane; ++p)
        copper[p].put(0, pitch * min({x(p), W - 1 - x(p), y(p), H - 1 - y(p)}) - 200);
    for (int i : {4, 96})
        for (int j : {4, 76})
            obstacle(0, 3, i * 1000, j * 1000, 0, 0, 3500, true);
    double px, py, l, t, w, h;
    int thermal;
    struct Thermal {
        int id, p, nx, ny;
    };
    vector<Thermal> islands;
    while (cin >> id >> mask >> px >> py >> l >> t >> w >> h >> oval >> thermal) {
        double r = oval ? min(w, h) / 2000 : 0;
        obstacle(id, mask, (l + w / 2) / 1000, (t + h / 2) / 1000, w / 2000 - r, h / 2000 - r, r, mask & 4);
        if (mask & 4)
            obstacle(id, 4, (l + w / 2) / 1000, (t + h / 2) / 1000, w / 2000 - r, h / 2000 - r, r + 200,
                     false);
        mask &= 3;
        if (id && mask) {
            int p = int(round(px / 50000)) + W * int(round(py / 50000));
            if (mask == 2)
                p += plane;
            nets[id].pads.push_back(p);
            if (thermal)
                islands.push_back({id, p, int(w / 1000000), int(h / 1000000)});
            if (mask == 3)
                tree[p] = tree[flip(p)] = id;
        }
    }
    // Filled and capped exposed-pad vias, nominal 1 mm pitch.
    for (auto island : islands) {
        int n = island.id;
        for (int i = -max(0, island.nx - 1); i <= max(0, island.nx - 1); i += 2)
            for (int j = -max(0, island.ny - 1); j <= max(0, island.ny - 1); j += 2) {
                int p = island.p + 10 * (i + j * W);
                if (maxWidth(p, n) < 450 || maxWidth(flip(p), n) < 450)
                    continue;
                draw(n, {p, flip(p)});
                tree[island.p] = n;
            }
    }
    auto edges = connections();

    vector<vector<int>> paths(edges.size()), best;
    int least = 100000;
    vector<bool> around(plane);
    for (int it = 0; it < 55; it++) {
        price = 72 + it * 36;
        // A pair of routes trapped between fixed neighbours cannot trade places.
        // Reopen their local neighbourhood if ordinary negotiation stalls.
        if (it > 18 && (it % 7) == 0) {
            fill(around.begin(), around.end(), false);
            for (int i = 0; i < edges.size(); i++) {
                auto &line = paths[i];
                int id = edges[i].id;
                apply(line, id, -1);
                for (int p : line)
                    if (grid[p].line.conflict(id)) {
                        for (int y = -18; y <= 18; y++)
                            for (int x = -18; x <= 18; x++) {
                                int k = p % plane + x + W * y;
                                if (k >= 0 && k < plane)
                                    around[k] = true;
                            }
                    }
                apply(line, id, 1);
            }
            for (int i = 0; i < edges.size(); i++) {
                auto &line = paths[i];
                int id = edges[i].id;
                if (any_of(line.begin(), line.end(), [&](int p) { return around[p % plane]; })) {
                    apply(line, id, -1);
                    line.clear();
                }
            }
            price = 150;
        }
        int changed = 0, missing = 0;
        for (int i = 0; i < edges.size(); i++) {
            auto e = edges[i];
            auto &l = paths[i];
            if (!l.empty()) {
                apply(l, e.id, -1);
                if (!clashes(l, e.id, true)) {
                    apply(l, e.id, 1);
                    continue;
                }
            }
            changed++;
            auto next = path(e, 100, nets[e.id].priority != 1);
            if (next.empty()) {
                if (l.empty())
                    missing++;
            } else
                l = move(next);
            apply(l, e.id, 1);
            if (nets[e.id].priority == 1)
                for (int p : l) {
                    for (int u = -8; u <= 8; u++)
                        for (int v = -8; v <= 8; v++)
                            if (u * u + v * v <= 60)
                                paired[p + u + W * v] = e.id;
                }
        }
        int bad = 0, total = 0;
        for (int i = 0; i < edges.size(); i++) {
            auto e = edges[i];
            auto &l = paths[i];
            apply(l, e.id, -1);
            int n = clashes(l, e.id, false);
            total += n;
            if (n || l.empty())
                bad++;
            apply(l, e.id, 1);
        }
        cerr << "pass " << it << " changed " << changed << " conflicts " << bad << " points " << total
             << " missing " << missing << endl;
        if (bad < least) {
            least = bad;
            best = paths;
        }
        if (!bad)
            break;
    }
    // Freeze the best compatible centre lines before expanding widths.
    for (int i = 0; i < edges.size(); i++)
        apply(paths[i], edges[i].id, -1);
    for (int i = 0; i < edges.size(); i++) {
        int id = edges[i].id;
        if (clashes(best[i], id, false))
            best[i].clear();
        apply(best[i], id, 1);
    }
    for (int i = 0; i < edges.size(); i++) {
        int id = edges[i].id, prev = -1;
        for (int p : best[i]) {
            if (prev >= 0 && abs(p - prev) >= plane) {
                obstacle(id, 3, x(p) * pitch, y(p) * pitch, 0, 0, 175, true);
                obstacle(id, 4, x(p) * pitch, y(p) * pitch, 0, 0, 200, false);
            } else
                for (int j = -35; j <= 35; j++)
                    for (int k = -35; k <= 35; k++) {
                        int b = p + k + j * W;
                        if (b >= 0 && b < 3 * plane)
                            copper[b].put(id, int(50 * sqrt(k * k + j * j)) - 53);
                    }
            prev = p;
        }
    }
    for (int i = 0; i < edges.size(); i++) {
        int id = edges[i].id;
        if (!best[i].empty())
            draw(id, best[i]);
    }

    fill(grid.begin(), grid.end(), Cell{});
    fill(vh.begin(), vh.end(), 0);
    fill(holes.begin(), holes.end(), 0);
    for (int i = 0; i < edges.size(); i++)
        if (best[i].empty()) {
            auto e = edges[i];
            auto line = path(e, 100, nets[e.id].priority != 1);
            if (line.empty())
                cerr << "Unrouted " << nets[e.id].name << " " << x(e.a) * .05 << "," << y(e.a) * .05 << endl;
            else
                draw(e.id, line);
        }
}
