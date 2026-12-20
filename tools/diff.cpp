// Coupled differential escape and lane search, driven by diff.py. All units mm.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <queue>
#include <vector>

#ifdef _WIN32
#define PUBLIC __declspec(dllexport)
#else
#define PUBLIC
#endif

namespace {
constexpr double step = 0.05, space = .106, halfWidth = .1075;
constexpr double viaRadius = .225;
struct Shape {
    double mask, net, x1, y1, x2, y2, radius, kind;
    // kind 0=rect, 1=track, 2=via, 3=rounded pad, 4=drilled pad
    double distance(double x, double y) const {
        double dx = std::max({x1-x, x-x2, 0.}), dy = std::max({y1-y, y-y2, 0.});
        if (kind == 1) {
            double vx=x2-x1, vy=y2-y1;
            double t = std::clamp(((x-x1)*vx+(y-y1)*vy) / (vx*vx+vy*vy),0.,1.);
            dx = x - x1 - vx*t;
            dy = y - y1 - vy*t;
        }
        return std::sqrt(dx*dx+dy*dy);
    }
};
struct Cell {
    float dist=1, mate=2, mateVia=2;
    int8_t sign=0;
    bool via=true;
    int from=-1;
    float cost=1e9;
    int dir=-1;
};
struct Todo {
    float f, g;
    int pos;
    bool operator<(const Todo& b) const { return f>b.f || (f==b.f && g<b.g); }
};
}

// Find the bundle centre first (mode 0), then each leg relative to that spine
// (mode 1) or its partner (mode 2). A paired via transition is preferred.
extern "C" PUBLIC int lane(const Shape *obs, int count, const double *args, double *out, int room) {
    const int mode=int(args[6]), net=int(args[7]);
    int margin=std::lround(args[8]/step);
    int x0=std::lround(args[0]/step), x1=std::lround(args[3]/step);
    int y0=std::lround(args[1]/step), y1=std::lround(args[4]/step);
    int xmin=std::max(0,std::min(x0,x1)-margin), ymin=std::max(0,std::min(y0,y1)-margin);
    int xmax=std::min(2000,std::max(x0,x1)+margin), ymax=std::min(1600,std::max(y0,y1)+margin);
    int width=xmax-xmin+1, height=ymax-ymin+1, plane=width*height;
    auto index=[&](int x,int y,int z){return z*plane + (y-ymin)*width+x-xmin;};
    std::vector<Cell> grid(plane*2);
    for (int i=0; i<count; i++) {
        Shape o = obs[i];
        bool guide=o.net==-2;
        bool mate=o.net==-3;
        bool skip=o.net==net || (mode==0 && o.net==int(args[9])) || guide;
        if (o.kind==1 && skip && !guide) continue;
        double range = o.radius + (guide || mate ? 1.15 : .63);
        int left=std::max(xmin,int(std::floor((std::min(o.x1,o.x2)-range)/step)));
        int right=std::min(xmax,int(std::ceil((std::max(o.x1,o.x2)+range)/step)));
        int top=std::max(ymin,int(std::floor((std::min(o.y1,o.y2)-range)/step)));
        int bottom=std::min(ymax,int(std::ceil((std::max(o.y1,o.y2)+range)/step)));
        if (left>right || top>bottom) continue;
        for(int y=top;y<=bottom;y++) for(int x=left;x<=right;x++){
            double d=o.distance(x*step,y*step);
            for (int z=0;z<2;z++) {
                Cell &s=grid[index(x,y,z)];
                // Filled, copper-capped vias may land in their own SMT pads.
                if (!guide && (!skip || o.kind==2 || o.kind==4) &&
                    d-o.radius < viaRadius+space) s.via=false;
                if (!(int(o.mask)&(1<<z))) continue;
                if (!skip) s.dist=std::min(s.dist,float(d-o.radius));
                if (guide || mate) {
                    if (o.kind==2) s.mateVia=std::min(s.mateVia,float(d));
                    else if (d<s.mate) {
                        s.mate=float(d);
                        s.sign=((o.x2-o.x1)*(y*step-o.y1)-(o.y2-o.y1)*(x*step-o.x1))<0?-1:1;
                    }
                }
            }
        }
    }
    std::priority_queue<Todo> queue;
    for(int z=0;z<2;z++) if(int(args[2])&(1<<z)){
        int id=index(x0,y0,z);
        if(grid[id].dist < (mode==0 ? .12 : space+.055)) continue;
        grid[id].cost=0;
        queue.push({0,0,id});
    }
    constexpr int dx[]={1,1,0,-1,-1,-1,0,1}, dy[]={0,1,1,1,0,-1,-1,-1};
    while(!queue.empty()) {
        auto [f,g,id]=queue.top();
        queue.pop();
        Cell &current=grid[id];
        if(current.cost < g) continue;
        int x=id%width+xmin, y=id%plane/width+ymin, z=id/plane;
        if(x==x1 && y==y1 && (int(args[5])&(1<<z))) {
            int n=0;
            for(int j=id;j!=-1;j=grid[j].from){
                if(n>=room) return -1;
                out[4*n]=(j%width+xmin)*step;
                out[4*n+1]=(j%plane/width+ymin)*step;
                out[4*n+2]=j/plane;
                out[4*n+3]=grid[j].dist;
                ++n;
            }
            return n;
        }
        for (int i=0;i<9;i++){
            bool via=i==8;
            if(via && (!current.via || current.dir==8)) continue;
            int u=x+(via?0:dx[i]), v=y+(via?0:dy[i]);
            if(u<=xmin || u>=xmax || v<=ymin || v>=ymax ||
               u<10 || v<10 || u>1990 || v>1590) continue;
            int nid=index(u,v,via?1-z:z);
            Cell &next=grid[nid];
            if(next.cost <= g || next.dist < (mode==0 ? .12 : space+.055)) continue;
            float cost=g;
            if(via) {
                cost+=mode==0 ? 6.f : (mode==2 && current.mateVia<.9 ? 2.4f : 4.6f);
            } else {
                float mult=1.f;
                if(mode==0) {
                    mult+= std::max(0.f, .47f-next.dist)*13;
                } else {
                    if(next.dist<space+halfWidth) mult+=1.75f;
                    else if(next.dist < .26f && (mode!=2 || next.mate>.39f)) mult+=.24f;
                    if(mode==1) {
                        mult+= std::min(.9f, std::abs(next.mate-.175f)*3.f);
                        if(next.sign*args[10] < 0) mult+=.52f;
                    } else if(mode==2) {
                        float delta=std::max(0.f,std::abs(next.mate-.35f)-.005f);
                        mult+= std::min(2.2f,delta*8.f)+std::min(.48f,delta*17.f);
                    }
                }
                cost+=mult * (i%2?.07071068f:.05f);
                if(current.dir>=0 && current.dir<8 && current.dir!=i){
                    int bend=std::abs(i-current.dir);
                    bend=std::min(bend,8-bend);
                    cost+=bend==1?.174f:.62f*(bend-1);
                }
            }
            if(cost >= next.cost) continue;
            next.cost=cost; next.from=id; next.dir=i;
            int ax=std::abs(u-x1), ay=std::abs(v-y1);
            float h=(std::max(ax,ay)*.05f+std::min(ax,ay)*.02071068f);
            if(!(int(args[5])&(1<<(nid/plane)))) h+=2.4f;
            queue.push({cost+1.23f*h,cost,nid});
        }
    }
    return 0;
}
