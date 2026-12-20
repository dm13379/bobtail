// KiCad geometry is rasterized on a 50 um grid. Distances and widths are in um.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <queue>
#include <string>
#include <vector>
using namespace std;

constexpr int W=2001, H=1601, plane=W*H, pitch=50;
int x(int i) {return i%W;}
int y(int i) {return i%plane/W;}
int flip(int i) {return i<plane ? i+plane : i-plane;}
int octile(int a,int b) {
    int dx=abs(x(a)-x(b)), dy=abs(y(a)-y(b));
    return 10*max(dx,dy)+4*min(dx,dy);
}

struct Clearance {
    // Only the two nearest different nets matter, since the current net can overlap itself.
    int first=-1, second=-1;
    short near1=1700, near2=1700;
    void put(int id,int d) {
        if(d>=near2) return;
        if(first==id) { near1=min<int>(near1,d); return; }
        if(d<near1) {
            near2=near1; second=first;
            near1=d; first=id;
        } else {near2=d; second=id;}
    }
    int gap(int id) const {return first==id ? near2 : near1;}
};
vector<Clearance> copper(plane*3);
vector<bool> noVia(plane), inPad(plane);
vector<int> tree(plane*3), paired(plane*3,-1);
vector<bool> reference(plane);

// A box with rounded ends covers circles, ovals, rectangular pads and hole keepouts.
void obstacle(int id,int mask,double cx,double cy,double hx,double hy,double r,bool pad) {
    double reach=r+1700;
    for(int j=max(0,int((cy-hy-reach)/pitch));j<=min(H-1,int((cy+hy+reach)/pitch));++j) {
        double dy=max(0.,abs(j*pitch-cy)-hy);
        for(int i=max(0,int((cx-hx-reach)/pitch));i<=min(W-1,int((cx+hx+reach)/pitch));++i) {
            double dx=max(0.,abs(i*pitch-cx)-hx);
            int d=int(sqrt(dx*dx+dy*dy)-r), k=i+j*W;
            if(mask&1) copper[k].put(id,d);
            if(mask&2) copper[k+plane].put(id,d);
            if(mask==3 || mask==4) copper[k+2*plane].put(id,d);
            if(d<325) {
                if(pad) noVia[k]=true;
                else inPad[k]=true;
            }
        }
    }
}

struct Net {
    string name;
    vector<int> pads;
    int width=100, priority=5, mate=-1;
    void classify() {
        auto has=[&](string s){return name.find(s)!=string::npos;};
        if(name=="GND") priority=2, width=250;
        else if(has("TX") || has("RX") || has("_D_P") || has("_D_N"))
            priority=1, width=210;
        else if(name=="VIN24" || has("DC_")) priority=3, width=3000;
        else if(name=="SW5") priority=0, width=2500;
        else if(name=="+5V") priority=3, width=2500;
        else if(name=="SW33" || name=="SW12") priority=0, width=600;
        else if((has("VBUS") && !has("ADC") && !has("EN") && !has("SENSE") && !has("HOST"))
                || has("_SW") || has("_VOUT") || has("VIN_")
                || (has("PD") && (has("_OUT") || has("_IN") || has("_FUSED"))))
            priority=0, width=1500;
        else if(name=="+1V2" || name=="+3V3") priority=4, width=600;
        else if(has("XTAL") || has("_XI") || has("_XO")) priority=0;
    }
};
map<int,Net> nets;
struct Edge {
    int id, a,b, length;
};
vector<Edge> connections() {
    vector<Edge> edges;
    for(auto& [id,n]:nets){
        auto pads=n.pads;
        if(n.name=="GND") {
            for(int p:pads) if(tree[p]!=id) edges.push_back({id,p,-1,0});
            continue;
        }
        // Build a Prim tree before prioritizing short connections across nets.
        for(int i=1;i<int(pads.size());++i) {
            int best=INT_MAX,u=0,v=i;
            for(int j=0;j<i;++j) for(int k=i;k<int(pads.size());++k) {
                int d=octile(pads[j],pads[k]);
                if(d<best) best=d,u=j,v=k;
            }
            swap(pads[i],pads[v]);
            edges.push_back({id,pads[i],pads[u],best});
        }
    }
    stable_sort(edges.begin(),edges.end(),[](Edge a,Edge b) {
        auto& m=nets[a.id]; auto& n=nets[b.id];
        if(m.priority!=n.priority) return m.priority<n.priority;
        if(m.priority==1) return min(a.id,m.mate)<min(b.id,n.mate);
        return a.length<b.length;
    });
    return edges;
}

struct Visit { int mark=0, cost=0, prev=-1; };
vector<Visit> visited(3*plane);
struct Node {
    int p,cost,estimate;
    bool operator<(const Node& o) const {
        return estimate==o.estimate ? cost<o.cost : estimate>o.estimate;
    }
};
int maxWidth(int i,int id) {
    // Reserve an extra 5 um against chord error between diagonal samples.
    return 2*(copper[i].gap(id)-105);
}
bool viaOK(int p,int id) {
    p%=plane;
    return !noVia[p] && maxWidth(p,id)>=350 && maxWidth(p+plane,id)>=350 && maxWidth(p+2*plane,id)>=400;
}

vector<int> path(Edge e, int minimum, bool inner=false) {
    static int sequence=0;
    ++sequence;
    const auto& net=nets[e.id];
    const bool ground=e.b<0;
    int target=net.width;
    priority_queue<Node> q[2];
    int side=0;
    vector<int> join;
    auto push=[&](int p,int cost,int prev) {
        auto& v=visited[p];
        int mark=side?-sequence:sequence;
        if(v.mark==-mark) {
            if(join.empty()) {
                for(int k=p;k!=-1;k=visited[k].prev) join.push_back(k);
                reverse(join.begin(),join.end());
                for(int k=prev;k!=-1;k=visited[k].prev) join.push_back(k);
            }
            return;
        }
        if(v.mark==mark && v.cost<=cost) return;
        v={mark,cost,prev};
        int h=ground ? 0 : octile(p,side?e.a:e.b)*13/10;
        q[side].push({p,cost,cost+h});
    };
    if(maxWidth(e.a,e.id)<minimum || (!ground && maxWidth(e.b,e.id)<minimum)) return {};
    push(e.a,0,-1);
    if(!ground) {side=1; push(e.b,0,-1);}
    // Alternate frontiers so a trapped destination does not cause a board-wide search.
    while(!q[0].empty() && (ground || !q[1].empty())) {
        if(!ground) side^=1;
        auto [p,cost,score]=q[side].top(); q[side].pop();
        int prev=visited[p].prev;
        if(visited[p].cost!=cost) continue;
        if(ground && (tree[p]==e.id || viaOK(p,e.id))) {
            vector<int> line;
            if(ground && tree[p]!=e.id) line.push_back(flip(p));
            while(p!=-1) { line.push_back(p); p=visited[p].prev; }
            return line;
        }
        for(int step:{-W,W,-1,1,-W-1,-W+1,W-1,W+1}) {
            int t=p+step;
            if(t==prev) continue;
            if(t>=2*plane && reference[t%plane]) continue;
            int width=maxWidth(t,e.id);
            if(width<minimum) continue;
            int extra=(prev!=-1 && p-prev!=step) ? 18 : 0;
            if(width<target) extra+=20*(target-width)/target+2;
            if(net.mate>0 && paired[t]!=net.mate) extra+=8;
            push(t,cost+extra+((abs(step)==1 || abs(step)==W)?10:14),p);
        }
        if(!ground && viaOK(p,e.id)) {
            int change=cost+(net.priority==1?1300:540)
                    +(inPad[p%plane]?300:0);
            for(int t=p%plane;t<(inner?3:2)*plane;t+=plane)
                if(t!=p && (t<2*plane || !reference[t%plane])) push(t,change,p);
        }
        if(!join.empty()) return join;
    }
    return join;
}

void emit(int id,int layer,int a,int b,int width) {
    cout<<id<<' '<<layer<<' '<<x(a)<<' '<<y(a)<<' '<<x(b)<<' '<<y(b)<<' '<<width<<'\n';
}
void draw(int id,const vector<int>& line, int diameter=350) {
    const auto& net=nets[id];
    for(size_t i=1;i<line.size();) {
        int a=line[i-1], b=line[i], step=b-a;
        if(abs(step)>=plane) {
            emit(id,2,a,b,diameter);
            obstacle(id,3,x(a)*pitch,y(a)*pitch,0,0,diameter/2,true);
            if(diameter<400) obstacle(id,4,x(a)*pitch,y(a)*pitch,0,0,200,false);
            tree[a]=tree[b]=id;
            ++i;
            continue;
        }
        auto choose=[&](int p) {
            int limit=min(maxWidth(p,id),maxWidth(p-step,id));
            if(limit>=net.width) return net.width;
            for(int w:{2000,1500,1000,750,500,350,250,200,150}) if(limit>=w) return w;
            return 100;
        };
        int width=choose(b);
        size_t start=i-1;
        while(++i<line.size() && line[i]-line[i-1]==step && choose(line[i])==width) b=line[i];
        emit(id,a>=2*plane ? 3 : a/plane,a,b,width);
        for(size_t j=start;j<i;++j) {
            int p=line[j];
            tree[p]=id;
            int r=width/2+1700;
            for(int dy=-r/pitch;dy<=r/pitch;++dy) {
                if(y(p)+dy<0 || y(p)+dy>=H) continue;
                for(int dx=max(-x(p),-r/pitch);dx<=min(W-1-x(p),r/pitch);++dx) {
                    int k=p+dx+dy*W;
                    double d=pitch*sqrt(double(dx*dx+dy*dy));
                    if(d>r) continue;
                    copper[k].put(id,int(d)-width/2-3);
                    if(net.priority==1 && p/plane==1 && d<=700) reference[k%plane]=true;
                    if(net.mate>0 && d<=390) paired[k]=id;
                }
            }
        }
    }
}
int main() {
    int count,id,mask,oval;
    cin>>count;
    map<string,int> ids;
    while(count--) {
        string name;
        cin>>id>>name;
        ids[name]=id;
        nets[id].name=name;
        nets[id].classify();
    }
    for(auto& [key,n]:nets) if(n.priority==1) {
        string other=n.name;
        if(other.back()=='P' || other.back()=='N') {
            other.back()=other.back()=='N'?'P':'N';
            if(ids.count(other)) n.mate=ids[other];
        }
    }
    for(int p=0;p<3*plane;++p)
        copper[p].put(0,pitch*min({x(p),W-1-x(p),y(p),H-1-y(p)})-200);
    for(int i:{4,96}) for(int j:{4,76}) obstacle(0,3,i*1000,j*1000,0,0,3500,true);
    double px,py,l,t,w,h;
    int thermal;
    struct Thermal {int id,p,nx,ny;};
    vector<Thermal> islands;
    while(cin>>id>>mask>>px>>py>>l>>t>>w>>h>>oval>>thermal) {
        double r=oval?min(w,h)/2000:0;
        obstacle(id,mask,(l+w/2)/1000,(t+h/2)/1000,w/2000-r,h/2000-r,r,mask&4);
        // A drill flag accompanies the outer copper bits. Enclose the slot or
        // hole within its pad envelope before applying the 0.30 mm inner rule.
        if(mask&4) obstacle(id,4,(l+w/2)/1000,(t+h/2)/1000,w/2000-r,h/2000-r,r+200,false);
        mask&=3;
        if(id && mask) {
            int p=int(round(px/50000))+W*int(round(py/50000));
            if(mask==2) p+=plane;
            nets[id].pads.push_back(p);
            if(thermal) islands.push_back({id,p,int(w/1000000),int(h/1000000)});
            if(mask==3) tree[p]=tree[flip(p)]=id;
        }
    }
    // Filled and capped exposed-pad vias, nominal 1 mm pitch.
    for(auto island:islands) {
        int n=island.id;
        for(int i=-max(0,island.nx-1);i<=max(0,island.nx-1);i+=2)
            for(int j=-max(0,island.ny-1);j<=max(0,island.ny-1);j+=2) {
                int p=island.p+10*(i+j*W);
                if(maxWidth(p,n)<450 || maxWidth(flip(p),n)<450) continue;
                draw(n,{p,flip(p)},450);
                tree[island.p]=n;
            }
    }
    auto edges=connections();
    // Measure whether static placement permits each connection before any
    // other signal competes for routing area. Report only genuinely blocked edges.
    for(auto edge:edges) if(path(edge,100).empty())
        cerr<<"Blocked by placement "<<nets[edge.id].name<<" near "<<x(edge.a)*.05<<","<<y(edge.a)*.05<<" mm\n";
    vector<Edge> pending;
    for(auto edge:edges) {
        auto line=path(edge,nets[edge.id].priority==1?210:100);
        if(line.empty() && nets[edge.id].priority==1) line=path(edge,100);
        if(line.empty()) pending.push_back(edge);
        else draw(edge.id,line);
    }
    int failed=0;
    for(auto edge:pending) {
        vector<int> line;
        if(nets[edge.id].priority==5 || nets[edge.id].priority==4) line=path(edge,100,true);
        if(line.empty()) {
            ++failed;
            cerr<<"Unrouted "<<nets[edge.id].name<<" near "<<x(edge.a)*.05<<","<<y(edge.a)*.05<<" mm\n";
        } else draw(edge.id,line);
    }
    cerr<<"Router: "<<failed<<" of "<<edges.size()<<" requested connections unresolved; see KiCad DRC for connectivity.\n";
}
