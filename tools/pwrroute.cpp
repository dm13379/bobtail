// Distance fields and octilinear path search for tools/pwrroute.py.
#include <algorithm>
#include <cmath>
#include <queue>
#include <vector>

#ifdef _WIN32
#define PUBLIC extern "C" __declspec(dllexport)
#else
#define PUBLIC extern "C"
#endif

namespace {
constexpr int scale = 20;
constexpr int stride = 100 * scale + 1, rows = 80 * scale + 1;
constexpr int plane = stride * rows, count = 3 * plane;
constexpr int steps[] = {1, stride + 1, stride, stride - 1, -1, -stride - 1, -stride, 1 - stride};
// Clearance in mm from a grid point to the nearest other-net copper envelope.
// The three planes are Front, Inner2 and Back. Inner1 is always GND.
std::vector<float> freeRadius(count), viaRadius(plane), cost(count);
std::vector<int> parent(count);
std::vector<int> visited, path;
struct Candidate {
    float estimate, cost;
    int pos;
    bool operator<(const Candidate& other) const { return estimate > other.estimate; }
};
}

PUBLIC void reset() {
    for (int y = 0; y < rows; y++) {
        int edge = std::min(y, rows - 1 - y);
        for (int x = 0; x < stride; x++) {
            float radius = std::min({edge, x, stride - 1 - x}) / float(scale) - 0.35f;
            int p = y * stride + x;
            freeRadius[p] = freeRadius[plane+p] = freeRadius[2*plane+p] = viaRadius[p] = radius;
        }
    }
}

// An obstacle is an axis-aligned rectangle, rounded ends or a swept circle.
// Radii include design-rule clearance and margin for the half-grid chord.
PUBLIC void paint(int mask, int rectangle, float x1, float y1, float x2, float y2, float r) {
    float dx = x2 - x1, dy = y2 - y1;
    float inv = 1.f / std::max(1e-8f, dx * dx + dy * dy);
    float extent = r + 3.f;
    int x0 = std::max(0, int((std::min(x1, x2) - extent) * scale));
    int y0 = std::max(0, int((std::min(y1, y2) - extent) * scale));
    int xend = std::min(stride - 1, int((std::max(x1, x2) + extent) * scale));
    int yend = std::min(rows - 1, int((std::max(y1, y2) + extent) * scale));
    for (int y = y0; y <= yend; y++) {
        float py = y / float(scale) - y1;
        for (int x = x0; x <= xend; x++) {
            float px = x / float(scale) - x1, a, b;
            if (rectangle) {
                a = std::max({-px, 0.f, px - dx});
                b = std::max({-py, 0.f, py - dy});
            } else {
                float t = std::clamp((px * dx + py * dy) * inv, 0.f, 1.f);
                a = px - t * dx;
                b = py - t * dy;
            }
            float d = std::sqrt(a * a + b * b) - r;
            int p = y * stride + x;
            if (mask & 1) freeRadius[p] = std::min(freeRadius[p], d);
            if (mask & 2) freeRadius[p + plane] = std::min(freeRadius[p + plane], d);
            if (mask & 4) freeRadius[p + 2*plane] = std::min(freeRadius[p + 2*plane], d);
            if (mask & 8) viaRadius[p] = std::min(viaRadius[p], d);
        }
    }
}

PUBLIC float viaSpace(int p) {
    return std::min({viaRadius[p], freeRadius[p], freeRadius[p + plane], freeRadius[p + 2*plane]});
}

PUBLIC int solve(const int* seeds, int n, int target, int goalMask,
                 float width, float viaExtent, float layerCost, float viaCost) {
    for (int p : visited) cost[p] = 0.f;
    visited.clear();
    path.clear();
    std::priority_queue<Candidate> queue;
    int loX = stride, hiX = 0, loY = rows, hiY = 0;
    for (int i = 0; i < n; i++) {
        int x = seeds[i] % stride, y = seeds[i] % plane / stride;
        loX = std::min(loX, x);
        loY = std::min(loY, y);
        hiX = std::max(hiX, x);
        hiY = std::max(hiY, y);
    }
    // Search from the new load towards the existing tree. An isolated land
    // can then be rejected without exploring every open area on the board.
    static std::vector<bool> goal(count);
    static std::vector<int> previousSeeds;
    for (int i : previousSeeds) goal[i] = false;
    previousSeeds.assign(seeds, seeds + n);
    for (int i : previousSeeds) goal[i] = true;
    auto score = [&](int p, int prev, float c) {
        if (cost[p] != 0 && c >= cost[p]) return;
        if (!cost[p]) visited.push_back(p);
        cost[p] = c;
        parent[p] = prev;
        int q = p % plane;
        int x = std::abs(q % stride - std::clamp(q % stride, loX, hiX));
        int y = std::abs(q / stride - std::clamp(q / stride, loY, hiY));
        float distance = std::max(x, y) + 0.41421356f * std::min(x, y);
        queue.push({c + 1.1f * distance * std::min(1.f, layerCost), c, p});
    };
    for (int i = 0; i < 3; i++) {
        if (!(goalMask & (1 << i))) continue;
        int p = target + plane * i;
        if (freeRadius[p] >= .05f) score(p, -1, 1.f);
    }
    while (!queue.empty()) {
        auto [estimate, c, p] = queue.top();
        queue.pop();
        if (cost[p] != c) continue;
        int layer = p / plane;
        int q = p % plane;
        if (goal[p]) {
            for (; p >= 0; p = parent[p]) path.push_back(p);
            std::reverse(path.begin(), path.end());
            return int(path.size());
        }
        bool inner = layer == 1;
        float requested = inner ? 2 * width : width;
        float unit = inner ? layerCost : 1.f;
        int prev = parent[p];
        int dir = prev < 0 || prev / plane != layer ? 0 : p - prev;
        for (int i = 0; i < 8; i++) {
            int next = p + steps[i];
            if (next == prev || freeRadius[next] < .05f) continue;
            float available = 2 * std::min(freeRadius[p], freeRadius[next]);
            // Minimise resistance while keeping neckdowns to short pad escapes.
            float resistance = std::max(1.f, requested / available);
            float step = (i & 1 ? 1.41421356f : 1.f) * unit * (0.25f + 0.75f * resistance);
            if (dir && dir != steps[i]) step += 6.f;
            score(next, p, c + step);
        }
        if (viaExtent > 0 && viaSpace(q) >= viaExtent) {
            for (int side : {0, 1, 2}) {
                if (side != layer) score(q + plane * side, p, c + viaCost * scale);
            }
        }
    }
    return 0;
}

PUBLIC void extract(int *positions, float *widths) {
    for (size_t i = 0; i < path.size(); i++) {
        positions[i] = path[i];
        widths[i] = 2 * freeRadius[path[i]];
    }
}
