// Offline, orthographic, Z-up mesh renderer for the StackChan control panel.
// Input: little-endian 3x4 transforms and indexed meshes from the licensed Strider rig.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <vector>
using namespace std;
namespace {
struct V {
    float x,y,z;
    V operator+(V a)const{return {x+a.x,y+a.y,z+a.z};}
    V operator-(V a)const{return {x-a.x,y-a.y,z-a.z};}
    V operator*(float a)const{return {x*a,y*a,z*a};}
};
float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
V unit(V a){return a*(1.f/sqrtf(max(1.e-17f,dot(a,a))));}
struct M {
    float a[12];
    V run(V p)const{return {a[0]*p.x+a[1]*p.y+a[2]*p.z+a[3],a[4]*p.x+a[5]*p.y+a[6]*p.z+a[7],a[8]*p.x+a[9]*p.y+a[10]*p.z+a[11]};}
};
struct Reader {
    const unsigned char *p; size_t left;
    template<class T> T read(){
        if(sizeof(T)>left)throw 1;
        T v;memcpy(&v,p,sizeof v);p+=sizeof v;left-=sizeof v;return v;
    }
    template<class T> const T* take(size_t count){
        if(!count || count>left/sizeof(T))throw 1;
        const T* v=reinterpret_cast<const T*>(p);
        p+=count*sizeof(T);left-=count*sizeof(T);return v;
    }
};
struct Face{uint32_t a,b,c;};
struct Part{unsigned nv,nt,rgb,flags;const V *v;const Face *f;};
struct Item{int part,count;V shift;const M* frames;};
struct Rig{
    vector<Part> parts;
    vector<Item> items;
    const M* body;
    M level;
    const V* feet;
    vector<float> depth;
    vector<uint32_t> pix;
    vector<V> tmp;
    int w,h,lo,hi;
    float frac,s,tx,ty,originZ;
    V right,up,eye;
    Rig(const unsigned char* data,int size){
        Reader r{data,size_t(size)};
        if(r.read<int>()!=0x53545244 || r.read<int>()!=120 ||
           r.read<int>()!=24 || r.read<int>()!=65)throw 1;
        body=r.take<M>(120);level=r.read<M>();
        for(int i=0;i<24;i++){
            Part p{};
            p.nv=r.read<unsigned>();p.nt=r.read<unsigned>();p.rgb=r.read<unsigned>();p.flags=r.read<unsigned>();
            p.v=r.take<V>(p.nv);p.f=r.take<Face>(p.nt);
            for(unsigned k=0;k<p.nt;k++)if(max({p.f[k].a,p.f[k].b,p.f[k].c})>=p.nv)throw 1;
            parts.push_back(p);
        }
        for(int i=0;i<65;i++){
            Item o{};
            o.part=r.read<int>();o.count=r.read<int>();o.shift=r.read<V>();
            if(o.part<0 || o.part>=24 || (o.count!=1 && o.count!=120))throw 1;
            o.frames=r.take<M>(o.count);items.push_back(o);
        }
        feet=r.take<V>(480);
        if(r.left)throw 1;
    }
    M sample(const M *p){
        M m;
        for(int k=0;k<12;k++)m.a[k]=p[lo].a[k]*(1-frac)+p[hi].a[k]*frac;
        return m;
    }
    V project(V p)const{
        p.z-=originZ;
        return {tx+s*dot(p,right),ty-s*dot(p,up),dot(p,eye)};
    }
    void path(V a,V b,unsigned color,float weight=1.0f){
        V v=b-a;
        int count=1+int(max(fabsf(v.x),fabsf(v.y)));
        if(count>30000)return;
        for(int n=0;n<=count;n++){
            V p=a+v*(float(n)/count);
            int x=int(p.x),y=int(p.y);
            int radius=int(weight);
            for(int j=max(0,y-radius);j<=min(h-1,y+radius);j++)
             for(int i=max(0,x-radius);i<=min(w-1,x+radius);i++)
               if(depth[j*w+i]<p.z+.18f)pix[j*w+i]=color;
        }
    }
    static unsigned lit(unsigned color,float gain,float spec){
        auto c=[&](int shift){return unsigned(min(255.f,((color>>shift)&255)*gain+spec));};
        return (c(16)<<16)|(c(8)<<8)|c(0);
    }
    void ground(float sideways,float travel,const M& pose){
        // Follow-camera grid scrolls at the displacement of the support feet.
        float a=fmodf(travel,20.f),b=fmodf(sideways,20.f);
        for(int i=-24;i<=24;i++){
            float x=20.f*i;
            path(project({x-b,-480,0}),project({x-b,480,0}),0xdde4df,0);
            path(project({-480,x-a,0}),project({480,x-a,0}),0xdde4df,0);
        }
        auto shadow=[&](V p,float radius,float strength){
            p.z=0;
            V v=project(p);
            float dx=radius*s,dy=dx*max(.08f,eye.z);
            for(int y=max(0,int(v.y-dy));y<min(h,int(v.y+dy)+1);y++){
                float b=(v.y-y)/dy;
                for(int x=max(0,int(v.x-dx));x<min(w,int(v.x+dx)+1);x++){
                    float u=(v.x-x)/dx,q=1-u*u-b*b;
                    if(q>0)pix[y*w+x]=lit(pix[y*w+x],1-strength*q*q,0);
                }
            }
        };
        shadow({0,0,0},100,.14f);
        for(int i=0;i<4;i++){
            V p=pose.run(feet[4*lo+i]*(1-frac)+feet[4*hi+i]*frac);
            shadow(p,16,.25f);
        }
    }
    void tri(V a,V b,V c,uint32_t rgb,unsigned flags){
        V ab=b-a,ac=c-a;
        float area=ab.x*ac.y-ab.y*ac.x;
        if(fabsf(area)<.008f)return;
        int x0=max(0,int(ceilf(min({a.x,b.x,c.x}))));
        int y0=max(0,int(ceilf(min({a.y,b.y,c.y}))));
        int x1=min(w-1,int(max({a.x,b.x,c.x})));
        int y1=min(h-1,int(max({a.y,b.y,c.y})));
        if(x0>x1 || y0>y1)return;
        float inv=1.f/area;
        V n=unit(cross({ab.x,-ab.y,ab.z*s},{ac.x,-ac.y,ac.z*s}));
        if(n.z<0)n=n*-1;
        V sun=V{-.43f,.78f,.45f};
        float diffuse=max(0.f,dot(n,sun));
        float spec=max(0.f,dot(n,V{-.253f,.458f,.851f}));
        spec*=spec;spec*=spec;spec*=spec;spec*=spec;
        float gain=.65f+.17f*n.y+.35f*diffuse+.12f*n.z;
        unsigned color=(flags&2)?rgb:lit(rgb,gain,(flags&4?6.f:19.f)*spec+5.f*diffuse);
        for(int y=y0;y<=y1;++y){
            int k=y*w+x0;
            float u=((x0-a.x)*ac.y-(y-a.y)*ac.x)*inv;
            float v=((y-a.y)*ab.x-(x0-a.x)*ab.y)*inv;
            for(int x=x0;x<=x1;++x,++k,u+=ac.y*inv,v-=ab.y*inv){
                if(u<-.00003f||v<-.00003f||u+v>1.00003f)continue;
                float z=a.z+ab.z*u+ac.z*v;
                if(z>depth[k]){depth[k]=z;pix[k]=color;}
            }
        }
    }
    void draw(int width,int height,float frame,float az,float el,float zoom,float explosion,float travel,
              int opts,unsigned char* out,float heading,float sideways){
        w=width*2;h=height*2;
        pix.assign(w*h,0xf2f5f1);depth.assign(w*h,-10000.f);
        lo=int(frame);hi=(lo+1)%120;frac=frame-lo;
        right={-cosf(az),sinf(az),0};
        eye={sinf(az)*cosf(el),cosf(az)*cosf(el),sinf(el)};
        up=cross(eye,right);
        bool head=opts&1;
        float span=(head?245.f:181.f)+explosion*169.f;
        s=min(w/(250.f+explosion*225.f),h/span)*zoom;
        originZ=(head?90.f:57.f)+explosion*76;
        tx=w*.50f;ty=h*.50f;
        M pose=(opts&4) && explosion==0?sample(body):level;
        pose.a[11]+=explosion*70;
        // Clockwise about world +Z, so +Y (forward) turns toward +X (right).
        const float ch=cosf(heading),sh=sinf(heading);
        for(int k=0;k<4;k++){
            float x=pose.a[k],y=pose.a[k+4];
            pose.a[k]=ch*x+sh*y;
            pose.a[k+4]=ch*y-sh*x;
        }
        if(opts&8)ground(sideways,travel,pose);
        for(auto& item:items){
            const Part& p=parts[item.part];
            if(!head && (p.flags&1))continue;
            M m=item.count==1?item.frames[0]:sample(item.frames);
            tmp.resize(p.nv);
            V delta=item.shift*explosion;
            for(unsigned j=0;j<p.nv;j++)tmp[j]=project(pose.run(m.run(p.v[j])+delta));
            for(unsigned j=0;j<p.nt;j++){
                Face f=p.f[j];tri(tmp[f.a],tmp[f.b],tmp[f.c],p.rgb,p.flags);
            }
        }
        if((opts&2) && explosion==0){
            for(int side=0;side<4;side++){
                for(int f=0;f<120;f++){
                    V a=project(pose.run(feet[f*4+side]));
                    V b=project(pose.run(feet[((f+1)%120)*4+side]));
                    path(a,b,side<2?0xe36130:0x008f7d,1);
                }
            }
        }
        for(int y=0;y<h;y+=2)for(int x=0;x<w;x+=2){
            unsigned sums[3]={};
            for(int j=0;j<2;j++)for(int i=0;i<2;i++){
                int k=(y+j)*w+x+i;unsigned c=pix[k];
                if(depth[k]>-1000 && x>0 && x+2<w && y>0 && y+2<h &&
                    (depth[k]-depth[k+1]>6||depth[k]-depth[k+w]>6||depth[k]-depth[k-1]>6||depth[k]-depth[k-w]>6))
                    c=lit(c,.69f,0);
                for(int k=0;k<3;k++)sums[k]+=(c>>(16-8*k))&255;
            }
            for(auto sum:sums)*out++=static_cast<unsigned char>(sum/4);
        }
    }
};
}
#define API extern "C" __declspec(dllexport)
API Rig* rig_create(const unsigned char* data,int size){
    if(!data||size<64)return nullptr;
    try{return new Rig(data,size);}catch(...){return nullptr;}
}
API void rig_release(Rig* rig){delete rig;}
API int rig_draw_steered(Rig* rig,int w,int h,float f,float az,float el,float zoom,float explode,
                 float travel,int opts,unsigned char* bytes,float heading,float sideways){
    if(!rig||!bytes||w<1||h<1||w>1600||h>1100||!(f>=0&&f<120)||!(zoom>=.25f&&zoom<=4)||
       !(explode>=0&&explode<=1)|| !isfinite(az+el+travel+heading+sideways))return 0;
    try{rig->draw(w,h,f,az,el,zoom,explode,travel,opts,bytes,heading,sideways);return 1;}catch(...){return 0;}
}
API int rig_draw(Rig* rig,int w,int h,float f,float az,float el,float zoom,float explode,
                 float travel,int opts,unsigned char* bytes){
    return rig_draw_steered(rig,w,h,f,az,el,zoom,explode,travel,opts,bytes,0.f,0.f);
}
