/* CityFlow minute-event engine. All queues and counters belong to the caller's run.
 * A dispatch cycle lasts 30 minutes. Vehicle assignment DP is exact only for
 * the candidate transfers and penalties generated in that single cycle. */
#include <math.h>
#include <stdlib.h>
#include <string.h>
#define MAX_SITE 128
#define FLEET 6
#define MASKS (1<<FLEET)
#define MINUTES 1440
#define MIN(a,b) ((a)<(b)?(a):(b))
#define MAX(a,b) ((a)>(b)?(a):(b))
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif
typedef struct { int from,to,count,priority; } Request;
typedef struct { int start,truck,base,from,to,pick,drop,planned,loaded,delivered,meters; } Task;
typedef struct { int stock,requests,rejected,full,waiting,riding,cargo,delivered,meters; } Frame;
typedef struct {int stock,requests,rejected,full,pushed,pulled,waiting; } Status;
typedef struct {int minute,end,from,to; } Ride;
static int bit(int flag,int v) {return (flag>>v)&1;}
static int minutes(int meters) {return (meters+349)/350;} /* speed 21 km/h */

/* Reorder a half hour's candidate requests to maximize weighted service,
 * penalizing truck kilometers and unreachable tasks. Do not use actual future trips. */
static int assign(const Request *req,int k,const int *loc,int trucks,int n,
                  const int *dist,int t,Task *out) {
    int val[MASKS]={0},prev[MAX_SITE][MASKS],options=1<<trucks;
    for(int m=1;m<options;m++)val[m]=-10000000;
    for(int i=0;i<k;i++){
        int old[MASKS];
        memcpy(old,val,sizeof(val));
        for(int m=0;m<options;m++)prev[i][m]=-1;
        int a=req[i].from,b=req[i].to;
        for(int v=0;v<trucks;v++){
            int x=dist[loc[v]*n+a],y=dist[a*n+b];
            if(minutes(x)+minutes(y)+6>29)continue;
            int benefit=req[i].priority-(x+y)/100;
            for(int m=0;m<options;m++)if(!bit(m,v)){
                int next=m|(1<<v);
                if(old[m]+benefit>val[next]){
                    val[next]=old[m]+benefit;prev[i][next]=v;
                }
            }
        }
    }
    int best=0,num=0;
    for(int m=0;m<options;m++)if(val[m]>val[best])best=m;
    for(int i=k-1;i>=0;i--){
        int v=prev[i][best];
        if(v<0)continue;
        int a=req[i].from,b=req[i].to,x=dist[loc[v]*n+a],y=dist[a*n+b];
        int pick=t+minutes(x)+3;
        Task job={t,v,loc[v],a,b,pick,pick+minutes(y)+3,req[i].count,0,0,x+y};
        out[num++]=job;best^=1<<v;
    }
    return num;
}

static int plan(int n,const int *cap,const Status *st,const double *net,int limit,
                const int *dist,int policy,Request *req) {
    int delta[MAX_SITE]={0},used[MAX_SITE]={0},k=0;
    for(int i=0;i<n;i++){
        double expected=policy==2?net[i]:0.0;
        double target=cap[i]*0.5+expected;
        delta[i]=st[i].stock-(int)round(MIN(cap[i]*.88,MAX(cap[i]*.12,target)));
    }
    /* Greedy candidate matching, one pickup or delivery per station per round. */
    for(;;){
        int best=-1,a=-1,b=-1,q=0;
        for(int i=0;i<n;i++)if(!used[i] && delta[i]>=2)
            for(int j=0;j<n;j++)if(!used[j] && delta[j]<=-2){
                int qty=MIN(limit,MIN(delta[i],-delta[j]));
                int priority=qty*13+2*(delta[i]-delta[j]);
                int score=priority-dist[i*n+j]/100;
                if(score>best){
                    a=i;b=j;q=qty;best=score;
                }
            }
        if(a<0)break;
        used[a]=used[b]=1;
        Request r={a,b,q,q*13+2*(delta[a]-delta[b])};
        req[k++]=r;
    }
    return k;
}

EXPORT int replay(int n,int event_count,const Ride *rides,const int *cap,
                  const int *dist,const double *forecast,int policy,int trucks,
                  int limit,int fill,int depot,Status *snap,Frame *frames,Task *tasks,
                  const int *active) {
    if(n<1||n>MAX_SITE||trucks<0||trucks>FLEET||limit<1||limit>24||
       fill<1||fill>99||depot<0||depot>=n||policy<0||policy>2)return -1;
    int *arrivals=calloc(MINUTES*n,sizeof(int));
    if(!arrivals)return -2;
    int total=0,loc[FLEET],truck_load[FLEET]={0},jobs=0,start=0,cursor=0;
    Status s[MAX_SITE]={0};
    Frame f={0};
    for(int i=0;i<n;i++){
        s[i].stock=(cap[i]*fill+50)/100;total+=s[i].stock;
    }
    for(int v=0;v<trucks;v++)loc[v]=depot;
    for(int t=0;t<MINUTES;t++){
        /* Retry blocked returns before other events. Each bike has a single state. */
        for(int j=0;j<n;j++){
            int back=arrivals[t*n+j];
            f.riding-=back;
            int placed=MIN(s[j].waiting,cap[j]-s[j].stock);
            s[j].waiting-=placed;s[j].stock+=placed;
            int extra=MAX(0,s[j].stock+back-cap[j]);
            s[j].stock+=back-extra;s[j].full+=extra;s[j].waiting+=extra;f.full+=extra;
        }
        if(t%30==0 && policy && trucks && active[t/30]){
            Request r[MAX_SITE];
            int k=plan(n,cap,s,forecast+(t/30)*n,limit,dist,policy,r);
            start=jobs;
            jobs+=assign(r,k,loc,trucks,n,dist,t,tasks+start);
            for(int h=start;h<jobs;h++)f.meters+=tasks[h].meters;
        }
        for(int h=start;h<jobs;h++){
            Task *a=tasks+h;
            int i=a->from,j=a->to,v=a->truck;
            if(t==a->pick){
                a->loaded=MIN(a->planned,MIN(s[i].stock,limit-truck_load[v]));
                s[i].stock-=a->loaded;s[i].pulled+=a->loaded;
                f.cargo+=a->loaded;truck_load[v]+=a->loaded;
            }
            if(t==a->drop){
                a->delivered=MIN(truck_load[v],cap[j]-s[j].stock);
                truck_load[v]-=a->delivered;f.cargo-=a->delivered;
                s[j].stock+=a->delivered;s[j].pushed+=a->delivered;
                f.delivered+=a->delivered;loc[v]=j;
            }
        }
        while(cursor<event_count && rides[cursor].minute==t){
            Ride r=rides[cursor++];
            int i=r.from;
            f.requests++;s[i].requests++;
            if(!s[i].stock){f.rejected++;s[i].rejected++;continue;}
            s[i].stock--;f.riding++;
            if(r.end<MINUTES)arrivals[r.end*n+r.to]++;
        }
        f.stock=f.waiting=0;
        for(int j=0;j<n;j++){
            f.stock+=s[j].stock;f.waiting+=s[j].waiting;
            if(s[j].stock<0||s[j].stock>cap[j]){free(arrivals);return -3;}
        }
        if(f.stock+f.riding+f.waiting+f.cargo!=total){free(arrivals);return -4;}
        if(t%15==14){
            memcpy(snap+(t/15)*n,s,n*sizeof(Status));frames[t/15]=f;
        }
    }
    free(arrivals);
    return cursor==event_count?jobs:-5;
}
