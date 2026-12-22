// Fixed-size CPU DQN. All memory is owned by the caller or fixed-size stack arrays.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <random>
#include <cstring>

constexpr int Count=1538, Capacity=50000, Batch=64;
struct Net {
    float w1[12][32], b1[32], w2[32][32], b2[32], w3[32][2], b3[2];
};
static_assert(sizeof(Net)==sizeof(float)*Count);
struct Item { float s[12], next[12]; int action, reward, terminal; };
struct Hidden { float x[12], h[32], g[32], q[2]; };

template<int N,int M>
static void dense(const float (&x)[N],const float (&w)[N][M],const float (&b)[M],float (&z)[M]) {
    std::copy_n(b,M,z);
    for (int i=0;i<N;i++)
        for (int j=0;j<M;j++) z[j]+=x[i]*w[i][j];
    if (M!=2) for (float& v:z) v=std::max(0.f,v);
}

static void forward(const Net& n,const float* s,Hidden& a) {
    // Same stateless unit conversion at actor and learner. No learned statistics.
    constexpr float scale[]={2,2,50,1,1,20,.025,.025,1,1,1,1};
    for (int i=0;i<12;i++)
        a.x[i]=std::clamp(s[i]*scale[i]-(i<2 ? 1.f : 0.f),-4.f,4.f);
    dense(a.x,n.w1,n.b1,a.h);
    dense(a.h,n.w2,n.b2,a.g);
    dense(a.g,n.w3,n.b3,a.q);
}

extern "C" int infer(const Net* n,const float* s,float* q) {
    Hidden a;
    forward(*n,s,a);
    q[0]=a.q[0]; q[1]=a.q[1];
    return q[1]>q[0];
}

// A sequence contains every decision observation followed by the terminal vector.
// The swing commits to forced neutral until termination, with undiscounted reward.
extern "C" void append(Item* ring,int start,const float* states,int n,int swung,int reward) {
    for (int i=0;i<n;i++) {
        Item& t=ring[(start+i)%Capacity];
        std::copy_n(states+12*i,12,t.s);
        t.terminal=(i==n-1);
        if (t.terminal) std::fill_n(t.next,12,0.f); // no bootstrap or next decision
        else std::copy_n(states+12*(i+1),12,t.next);
        t.action=t.terminal && swung;
        t.reward=t.terminal ? reward : 0;
    }
}

static float gradient(const Net& n,const Net& target,const Item& t,Net& d) {
    Hidden a,b;
    forward(n,t.s,a);
    float y=t.reward;
    if (!t.terminal) {
        forward(target,t.next,b);
        y+=std::max(b.q[0],b.q[1]); // gamma = 1
    }
    const int k=t.action;
    const float error=a.q[k]-y;
    const float delta=std::clamp(error,-1.f,1.f)/Batch;
    d.b3[k]+=delta;
    float dg[32];
    for (int j=0;j<32;j++) {
        d.w3[j][k]+=delta*a.g[j];
        dg[j]=a.g[j]>0 ? delta*n.w3[j][k] : 0;
        d.b2[j]+=dg[j];
    }
    for (int i=0;i<32;i++) {
        if (a.h[i]<=0) continue;
        float dh=0;
        for (int j=0;j<32;j++) {
            d.w2[i][j]+=a.h[i]*dg[j];
            dh+=n.w2[i][j]*dg[j];
        }
        d.b1[i]+=dh;
        for (int j=0;j<12;j++) d.w1[j][i]+=dh*a.x[j];
    }
    return (std::abs(error)<=1 ? .5f*error*error : std::abs(error)-.5f)/Batch;
}

extern "C" float update(float* state,const Item* ring,int size,int step,uint32_t seed) {
    Net n,target,d{};
    std::memcpy(&n,state,sizeof(n));
    std::memcpy(&target,state+Count,sizeof(target));
    std::mt19937 rng(seed);
    std::uniform_int_distribution<int> draw(0,size-1);
    float loss=0;
    for (int i=0;i<Batch;i++) loss+=gradient(n,target,ring[draw(rng)],d);
    float grad[Count];
    std::memcpy(grad,&d,sizeof(d));
    float *m=state+2*Count,*v=state+3*Count;
    const float l=.001/(1-std::pow(.9,step));
    const float inv=1/(1-std::pow(.999,step));
    for (int i=0;i<Count;i++) {
        m[i]=.9f*m[i]+.1f*grad[i];
        v[i]=.999f*v[i]+.001f*grad[i]*grad[i];
        state[i]-=l*m[i]/(std::sqrt(v[i]*inv)+1e-8f);
    }
    if (step%500==0) std::memcpy(state+Count,state,sizeof(n));
    return loss;
}
