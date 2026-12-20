// Grid routing after fixed differential and converter paths. Lengths in mm.
#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iostream>
#include <limits>
#include <numeric>
#include <queue>
#include <string>
#include <vector>
using namespace std;

constexpr int scale=10;
constexpr int W=100*scale, H=80*scale, Plane=W*H, Via=3*Plane, INF=1000000000;
constexpr double pitch=1./scale, tw=.10, space=.10, drill=.20;
double vd=.45;
constexpr int dx[8]={1,1,0,-1,-1,-1,0,1}, dy[8]={0,1,1,1,0,-1,-1,-1};
constexpr int step[8]={1,W+1,W,W-1,-1,-W-1,-W,-W+1};
int X(int p){return p%W;}
int Y(int p){return p%Plane/W;}
int Z(int p){return p/Plane;}
int node(int x,int y,int z){return z*Plane+y*W+x;}
int lengthCost(int a,int b){
    int x=abs(X(a)-X(b)), y=abs(Y(a)-Y(b));
    return 10*max(x,y)+4*min(x,y);
}
struct Node {
    int fixed=0, history=0;
    unsigned short occupied=0, extra=0;
    bool target=false, ownVia=false;
    int cost=INF, parent=-1;
    void block(int net){
        if(!fixed) fixed=net;
        if(fixed!=net) fixed=-1;
    }
    bool forbidden(int net) const{return fixed && fixed!=net;}
};
vector<Node> grid(4*Plane);
vector<int> ssVias,groundPins;
struct Island {
    string label;
    bool plane=false;
    vector<int> anchors;
};
struct Path {
    vector<int> nodes;
    string terminal;
};
struct Net {
    int id;
    string name;
    vector<Island> islands;
    vector<Path> paths;
    vector<string> errors;
    int hits=0;
    int span=0;
};
vector<Net> nets(2);
Net& getNet(int id) {
    if((int)nets.size()<=id) nets.resize(id+1);
    nets[id].id=id;
    return nets[id];
}

template<typename F>
void box(double xmin,double ymin,double xmax,double ymax,F process) {
    for(int y=max(0,(int)floor(ymin/pitch)); y<=min(H-1,(int)ceil(ymax/pitch)); ++y)
        for(int x=max(0,(int)floor(xmin/pitch)); x<=min(W-1,(int)ceil(xmax/pitch)); ++x)
            process(node(x,y,0),x*pitch,y*pitch);
}
// Move clearance is checked at vertices. A small allowance covers the
// chord between 0.1 mm samples grazing a rounded obstacle at 45 degrees.
double allowance(double radius) {
    return sqrt(radius*radius + pitch*pitch*.5) - 1e-8;
}
void keepout(int pos,int net,int mask,double dist,double gap) {
    if(dist < allowance(gap+tw/2))
        for(int z=0;z<3;++z) if(mask&(1<<z)) grid[pos+z*Plane].block(net);
    if(dist < gap+vd/2-1e-8) grid[pos+Via].block(net);
}
double padDistance(double x,double y,double w,double h,bool rounded) {
    double r=rounded ? min(w,h)/2:0;
    return hypot(max(0.,abs(x)-w/2+r),max(0.,abs(y)-h/2+r))-r;
}
void input(istream& f) {
    for(int i=0;i<Plane;++i){
        int x=min(X(i),W-X(i)), y=min(Y(i),H-Y(i));
        if(min(x,y)<.4*scale || hypot(x-4*scale,y-4*scale)<3.36*scale)
            for(int z=0;z<3;++z) grid[i+z*Plane].fixed=-1;
        if(min(x,y)<(.35+vd/2)*scale || hypot(x-4*scale,y-4*scale)<(3.3+vd/2)*scale) grid[i+Via].fixed=-1;
    }
    char cmd;
    int nid=0;
    while(f>>cmd) {
        int net,mask;
        double x,y,w,h,d;
        if(cmd=='P') {
            double slot; bool rounded,plated;
            f>>net>>mask>>x>>y>>w>>h>>rounded>>d>>slot>>plated;
            box(x-w/2-.65,y-h/2-.65,x+w/2+.65,y+h/2+.65,[&](int i,double a,double b){
                double r=padDistance(a-x,b-y,w,h,rounded);
                if(!d || plated) keepout(i,net,mask,r,space);
                if(r<drill/2+.05) grid[i+Via].extra=120;
                if(d) {
                    if(plated && r<drill/2+.30-1e-8) grid[i+Via].block(net);
                    r=padDistance(a-x,b-y,w>h?slot:d,w>h?d:slot,true);
                    keepout(i,net,7,r,plated?.30:.20);
                    if(r<drill/2+.45-1e-8) grid[i+Via].fixed=-1;
                }
            });
            if(net==1 && d) groundPins.push_back(node(lround(x/pitch),lround(y/pitch),0));
        } else if(cmd=='K') {
            double a,b;
            f>>x>>y>>a>>b;
            box(x-vd/2,y-vd/2,a+vd/2,b+vd/2,[&](int i,double xp,double yp){
                if(xp>=x-tw/2 && yp>=y-tw/2 && xp<=a+tw/2 && yp<=b+tw/2)
                    grid[i].fixed=-1;
                grid[i+Via].fixed=-1;
            });
        } else if(cmd=='V') {
            int ss;
            f>>net>>x>>y>>w>>d>>ss;
            box(x-.8,y-.8,x+.8,y+.8,[&](int i,double a,double b){
                double r=hypot(a-x,b-y);
                keepout(i,net,7,r-w/2,space);
                if(r<(d+drill)/2+.2-1e-8) grid[i+Via].fixed=-1;
            });
            if(ss && net!=1) ssVias.push_back(node(lround(x/pitch),lround(y/pitch),0));
            if(net==1) groundPins.push_back(node(lround(x/pitch),lround(y/pitch),0));
        } else if(cmd=='T') {
            double a,b; int ss;
            f>>net>>mask>>x>>y>>a>>b>>w>>ss;
            double u=a-x,v=b-y,len=max(1e-15,u*u+v*v);
            double pad=w/2+.8;
            box(min(x,a)-pad,min(y,b)-pad,max(x,a)+pad,max(y,b)+pad,[&](int i,double px,double py){
                double t=clamp(((px-x)*u+(py-y)*v)/len,0.,1.);
                double r=hypot(px-x-t*u,py-y-t*v)-w/2;
                keepout(i,net,mask,r,space);
                if(ss==1 && mask==2 && r<.56) grid[i+2*Plane].fixed=-1;
                if(ss==2 && mask==2 && r<.56) grid[i+2*Plane].extra=150;
                if(ss && r<.5+vd/2) {
                    if(r<.5) for(int z=0;z<2;++z) if(mask&(1<<z)) grid[i+z*Plane].extra=30;
                    // The In2 ground pour has a 0.15 mm antipad. Keep it
                    // clear of the B.Cu pair, favour a wider margin in open space.
                    if(mask==2 && ss==1 && r<.15+vd/2-1e-8) grid[i+Via].block(1);
                    grid[i+Via].extra=max<unsigned short>(grid[i+Via].extra,ss==1 ? 300 : 180);
                }
            });
        } else if(cmd=='I') {
            Island s;
            f>>nid>>s.label>>s.plane;
            getNet(nid).islands.push_back(move(s));
        } else if(cmd=='A') {
            f>>mask>>x>>y>>w>>h;
            Island &isle=nets[nid].islands.back();
            // Stay inside the actual copper, including at rounded pad corners.
            int cx=lround(x/pitch), cy=lround(y/pitch);
            int ax=max(0,int((w/2-.10)/pitch)), ay=max(0,int((h/2-.10)/pitch));
            for(int z=0;z<3;++z) if(mask & (1<<z)) {
                for(int j=cy-ay;j<=cy+ay;++j) for(int i=cx-ax;i<=cx+ax;++i) {
                    if(i<0||i>=W||j<0||j>=H) continue;
                    int p=node(i,j,z);
                    if((ax||ay) && padDistance(i*pitch-x,j*pitch-y,w,h,true)>-.04) continue;
                    if(!grid[p].forbidden(nid)) isle.anchors.push_back(p);
                }
            }
        } else if(cmd=='N') {
            string name;
            f>>net>>name;
            getNet(net).name=name;
        } else throw runtime_error("invalid router record");
    }
    if(!f.eof()) throw runtime_error("invalid router data");
}

// For pairs of 100 um traces on a 100 um grid, forbidden vertex
// separations are exactly the 8 neighbours plus the centre. Through
// vias also reserve all copper layers around their common centre.
vector<int> tt,tv, vv;
void makeStencils() {
    for(int y=-scale;y<=scale;++y) for(int x=-scale;x<=scale;++x){
        int delta=y*W+x;
        double r=hypot(x,y)*pitch+1e-8;
        if(r<tw+space) tt.push_back(delta);
        if(r<(tw+vd)/2+space) tv.push_back(delta);
        if(r<vd+space) vv.push_back(delta);
    }
}
void stamp(int p,int sign) {
    if(p<Via) {
        for(int d:tt) grid[p+d].occupied+=sign;
        for(int d:tv) grid[p%Plane+Via+d].occupied+=sign;
    } else {
        for(int d:tv) for(int z=1;z<=3;++z) grid[p-z*Plane+d].occupied+=sign;
        for(int d:vv) grid[p+d].occupied+=sign;
    }
}
void stamp(const Net& n,int sign) {
    for(auto& path:n.paths)
        for(int p:path.nodes) stamp(p,sign);
}
struct Open {
    int f,g,p;
    bool operator<(const Open& other)const {
        if(f!=other.f)return f>other.f;
        return g<other.g;
    }
};
vector<int> touched,targets,ownVias;
void mark(int p) {
    if(!grid[p].target) {
        grid[p].target=true;
        targets.push_back(p);
    }
}
void attach(const Island& s) {
    for(int p:s.anchors) mark(p);
}
void attach(const Path& path) {
    for(int p:path.nodes) {
        if(p<Via) mark(p);
        else {
            for(int z=1;z<=3;++z) mark(p-z*Plane);
            for(int d:vv) {
                grid[p+d].ownVia=true;
                ownVias.push_back(p+d);
            }
        }
    }
}
void clearMarks() {
    for(int p:targets) grid[p].target=false;
    for(int p:ownVias) grid[p].ownVia=false;
    targets.clear();
    ownVias.clear();
}

int present=50;
bool finalPass=false;
long long visits=0;
Path search(const Net& n,const Island& start,int goal) {
    bool ground=n.id==1;
    priority_queue<Open> q;
    int best=INF,finish=-1,viaEnd=-1;
    auto consider=[&](int p,int parent,int g){
        Node &s=grid[p];
        if(g>=s.cost || s.forbidden(n.id) || (finalPass && s.occupied)) return;
        g+=s.history+(s.occupied?present:0);
        if(g>=s.cost||g>=best) return;
        if(s.cost==INF) touched.push_back(p);
        s.cost=g; s.parent=parent;
        int h=0;
        if(!ground && !s.target) {
            h=lengthCost(p,goal)*2;
            if(Z(p)!=Z(goal)) h+=345;
        }
        q.push({g+h,g,p});
    };
    for(int p:start.anchors) consider(p,-1,0);
    while(!q.empty()) {
        auto cur=q.top();
        q.pop();
        int p=cur.p,g=cur.g;
        if(cur.f>=best) break;
        if(g!=grid[p].cost) continue;
        ++visits;
        if(grid[p].target) {
            finish=p; viaEnd=-1;
            break;
        }
        int z=Z(p), last=p-grid[p].parent;
        for(int k=0;k<8;++k) {
            int r=p+step[k];
            int cost=(k&1)?14:10;
            if(z==2) cost+=4;
            if(last!=step[k] && grid[p].parent>=0) cost+=11;
            consider(r,p,g+cost+grid[r].extra);
        }
        int vp=p%Plane+Via;
        auto& v=grid[vp];
        if(v.forbidden(n.id)||v.ownVia||(finalPass&&v.occupied)) continue;
        int vg=g+(ground?75:345)+v.history+v.extra+(v.occupied?present*4:0);
        if(ground) {
            if(vg<best){best=vg;finish=p;viaEnd=vp;}
        } else {
            for(int j=0;j<3;++j) if(j!=z)
                consider(p%Plane+j*Plane,p,vg);
        }
    }
    Path result;
    result.terminal=start.label;
    if(viaEnd>=0) result.nodes.push_back(viaEnd);
    while(finish>=0) {
        result.nodes.push_back(finish);
        int from=grid[finish].parent;
        if(from>=0 && Z(finish)!=Z(from)) result.nodes.push_back(Via+finish%Plane);
        finish=from;
    }
    for(int p:touched) grid[p].cost=INF;
    touched.clear();
    return result;
}

void route(Net& n) {
    n.paths.clear();
    n.errors.clear();
    n.hits=0;
    vector<const Island*> left;
    for(auto& isle:n.islands) {
        if(n.id==1 && isle.plane) attach(isle);
        else if(isle.anchors.empty()) n.errors.push_back("no-access "+isle.label);
        else left.push_back(&isle);
    }
    if(n.id!=1 && !left.empty()) {
        auto root=max_element(left.begin(),left.end(),[](auto a,auto b){
            return a->anchors.size()<b->anchors.size();
        });
        attach(**root);
        left.erase(root);
    }
    vector<int> dist(left.size(),INF),goal(left.size(),-1);
    size_t frontier=0;
    while(!left.empty()) {
        size_t closest=0;
        if(n.id!=1){
            for(size_t i=0;i<left.size();++i) if(left[i]){
                // Update the distances only to the newly built part of the tree.
                for(int s:left[i]->anchors) for(size_t t=frontier;t<targets.size();++t) {
                    int p=targets[t];
                    int d=lengthCost(p,s)+(Z(s)==Z(p)?0:300);
                    if(d<dist[i]){
                        dist[i]=d; goal[i]=p;
                    }
                }
                if(dist[i]<dist[closest]) closest=i;
            }
        }
        frontier=targets.size();
        auto current=left[closest];
        Path branch=search(n,*current,goal[closest]);
        if(branch.nodes.empty()) n.errors.push_back("open "+current->label);
        else {
            attach(*current);
            attach(branch);
            n.paths.push_back(move(branch));
        }
        left.erase(left.begin()+closest);
        dist.erase(dist.begin()+closest);
        goal.erase(goal.begin()+closest);
    }
    clearMarks();
}

int congestion(Net& n,bool update) {
    stamp(n,-1);
    int count=0;
    for(auto& path:n.paths) {
        bool conflict=false;
        for(int p:path.nodes) if(grid[p].occupied) {
            conflict=true;
            ++count;
            if(update) {
                grid[p].history+=(p<Via?40:140);
                if(p>=Via) for(int d:tt) grid[p+d].history+=35;
            }
        }
        if(conflict && !update) n.errors.push_back("conflict "+path.terminal);
    }
    stamp(n,1);
    return n.hits=count;
}
void returnVias(ostream& out) {
    vector<int> returns=groundPins;
    for(auto& path:nets[1].paths) for(int p:path.nodes)
        if(p>=Via) returns.push_back(p-Via);
    auto distance=[](int a,int b){return hypot(X(a)-X(b),Y(a)-Y(b))*pitch;};
    double worst=0;
    for(int p:ssVias) {
        double d=INF;
        int candidate=-1;
        for(int q:returns) d=min(d,distance(p,q));
        if(d>1.1) {
            for(int y=max(0,Y(p)-35); y<=min(H-1,Y(p)+35); ++y)
                for(int x=max(0,X(p)-35); x<=min(W-1,X(p)+35); ++x) {
                    int r=node(x,y,0);
                    auto& v=grid[r+Via];
                    if(v.occupied || v.forbidden(1)) continue;
                    double span=distance(r,p);
                    if(span<d) {d=span; candidate=r;}
                }
            if(candidate>=0) {
                returns.push_back(candidate);
                stamp(candidate+Via,1);
                out<<"V GND "<<X(candidate)*pitch<<" "<<Y(candidate)*pitch<<" "<<vd<<" "<<drill<<"\n";
            }
        }
        worst=max(worst,d);
    }
    cerr<<ssVias.size()<<" USB vias, "<<returns.size()-groundPins.size()<<" additional GND vias, "
        <<"worst distance to ground return "<<worst<<" mm\n";
}
void emit(ostream& out,const vector<Net>& result) {
    for(const auto& n:result) {
        for(const string &e:n.errors) out<<"E "<<n.name<<" "<<e<<"\n";
        for(const auto& path:n.paths) {
            auto& nodes=path.nodes;
            for(size_t i=0;i<nodes.size();){
                int p=nodes[i];
                if(p>=Via) {
                    out<<"V "<<n.name<<" "<<X(p)*pitch<<" "<<Y(p)*pitch<<" "<<vd<<" "<<drill<<"\n";
                    ++i;
                    continue;
                }
                size_t j=i;
                while(j+1<nodes.size() && nodes[j+1]<Via) ++j;
                if(j>i){
                    out<<"T "<<n.name<<" "<<Z(p)<<" "<<tw;
                    for(size_t t=i;t<=j;++t) {
                        if(t>i&&t<j && nodes[t+1]-nodes[t]==nodes[t]-nodes[t-1]) continue;
                        out<<" "<<X(nodes[t])*pitch<<" "<<Y(nodes[t])*pitch;
                    }
                    out<<"\n";
                }
                i=j+1;
            }
        }
    }
}

void replaceAll(const vector<Net>& replacement) {
    for(auto& n:nets) stamp(n,-1);
    nets=replacement;
    for(auto& n:nets) stamp(n,1);
}
int closeRoutes(const vector<int>& order) {
    finalPass=true;
    int unresolved=0;
    for(int id:order) if(nets[id].hits) {
        auto& n=nets[id];
        stamp(n,-1); route(n); stamp(n,1);
        unresolved+=(int)n.errors.size();
    }
    finalPass=false;
    return unresolved;
}
int main(int argc,char** argv) {
    if(argc!=5) return 2;
    vd=stod(argv[4]);
    ifstream f(argv[1]);
    if(!f) return 3;
    input(f); makeStencils();
    vector<int> order;
    for(auto &n:nets) if(n.islands.size()>1 || n.id==1) {
        order.push_back(n.id);
        int minX=W,maxX=0,minY=H,maxY=0;
        for(auto& isle:n.islands) for(int p:isle.anchors){
            minX=min(minX,X(p));maxX=max(maxX,X(p));
            minY=min(minY,Y(p));maxY=max(maxY,Y(p));
        }
        n.span=maxX-minX+maxY-minY;
    }
    sort(order.begin(),order.end(),[](int a,int b){return nets[a].span<nets[b].span;});
    int rounds=stoi(argv[3]), best=INF;
    vector<Net> snapshot;
    for(int k=0;k<rounds;++k) {
        // A periodic reduction in the present congestion penalty lets a
        // blocked fan-out negotiate space with previously conflict-free nets.
        present=min(450,45+22*k);
        if(k%16==15) present/=2;
        visits=0;
        int active=0, errors=0, clashes=0, hits=0;
        for(int id:order) {
            auto& n=nets[id];
            if(k && !n.hits) continue;
            ++active;
            stamp(n,-1);
            route(n);
            if(!k) for(const auto& e:n.errors) cerr<<"Initial "<<n.name<<" "<<e<<"\n";
            stamp(n,1);
        }
        for(int id:order) {
            auto& n=nets[id];
            hits+=congestion(n,true);
            clashes+=n.hits>0;
            errors+=(int)n.errors.size();
        }
        cerr<<"Pass "<<k+1<<": routed "<<active<<", opens "<<errors<<", conflicts "<<clashes
            <<" ("<<hits<<" nodes), expanded "<<visits<<"\n";
        if(hits+errors*100<best){
            best=hits+errors*100;
            snapshot=nets;
        }
        if(!hits) break;
        if((k+1)%10==0 && clashes<20) {
            auto prior=nets;
            if(!closeRoutes(order)) {
                snapshot=nets;
                break;
            }
            replaceAll(prior);
        }
        reverse(order.begin(),order.end());
        stable_sort(order.begin(),order.end(),[](int a,int b){return nets[a].hits>nets[b].hits;});
    }
    replaceAll(snapshot);
    for (int id:order) if(nets[id].hits){
        const auto& n=nets[id];
        stamp(n,-1);
        for(const auto& path:n.paths)
            for(int p:path.nodes) if(grid[p].occupied)
                cerr<<"Conflict "<<n.name<<" "<<path.terminal<<" "<<X(p)*pitch<<" "<<Y(p)*pitch<<" "<<Z(p)<<"\n";
        stamp(n,1);
    }
    closeRoutes(order);
    for(int id:order) congestion(nets[id],false);
    ofstream out(argv[2]);
    returnVias(out);
    emit(out,nets);
    return !out;
}
