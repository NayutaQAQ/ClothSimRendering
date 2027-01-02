// XPBD distance constraints and capsule projection. Buffers belong to Python.
#include <cmath>
#include <algorithm>
struct V {
    double x,y,z;
    V operator+(V b) const {return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b) const {return {x-b.x,y-b.y,z-b.z};}
    V operator*(double k) const {return {x*k,y*k,z*k};}
    double dot(V b) const {return x*b.x+y*b.y+z*b.z;}
};
struct Edge {double a,b,length,alpha,mult;};
struct Capsule {V a,b; double radius;};
extern "C" __declspec(dllexport) int project(V* p, int n, double* w, Edge* edges, int ne,
                                            Capsule* caps, int nc, int iterations) {
    int contacts=0;
    for(int k=0;k<ne;k++) edges[k].mult=0;
    for(int it=0;it<iterations;it++) {
        for(int k=0;k<ne;k++) {
            Edge& e=edges[k]; int a=int(e.a),b=int(e.b);
            V d=p[a]-p[b]; double l=std::sqrt(d.dot(d));
            if(l<1e-10) continue;
            double dl=(e.length-l-e.alpha*e.mult)/(w[a]+w[b]+e.alpha);
            e.mult+=dl;
            p[a]=p[a]+d*(dl*w[a]/l); p[b]=p[b]-d*(dl*w[b]/l);
        }
        for(int k=0;k<nc;k++) {
            auto c=caps[k]; V axis=c.b-c.a; double inv=1/axis.dot(axis);
            for(int j=0;j<n;j++) if(w[j]) {
                V q=p[j]-c.a;
                V d=q-axis*std::clamp(q.dot(axis)*inv,0.,1.);
                double r2=d.dot(d);
                if(r2<c.radius*c.radius && r2>1e-18) {
                    p[j]=p[j]+d*(c.radius/std::sqrt(r2)-1); contacts++;
                }
            }
        }
    }
    return contacts;
}
