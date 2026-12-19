/* Compile as a standalone translation unit so we can test the internal solver. */
#include "../native/replay.c"
#include <stdio.h>
#define SIZE 12
static int brute(Request *jobs,int count,int v,int trucks,int available,
                 const int *loc,const int *dist) {
    if(v==trucks)return 0;
    int best=brute(jobs,count,v+1,trucks,available,loc,dist);
    for(int j=0;j<count;j++) {
        if(!(available&(1<<j)))continue;
        Request p=jobs[j];
        int a=dist[loc[v]*SIZE+p.from],b=dist[p.from*SIZE+p.to];
        if((a+349)/350+(b+349)/350>23)continue;
        int value=p.priority-(a+b)/100+
            brute(jobs,count,v+1,trucks,available^(1<<j),loc,dist);
        if(value>best)best=value;
    }
    return best;
}
int main(void){
    srand(104);
    int dist[SIZE*SIZE]={0},loc[FLEET]={0};
    for(int test=0;test<1000;test++){
        int trucks=1+rand()%5,count=rand()%7;
        Request jobs[6]={0};
        Task tasks[6]={0};
        for(int i=0;i<SIZE;i++)for(int j=0;j<i;j++)
            dist[i*SIZE+j]=dist[j*SIZE+i]=rand()%6000;
        for(int i=0;i<count;i++){
            jobs[i].from=i;
            jobs[i].to=i+6;
            jobs[i].priority=rand()%150;
            jobs[i].count=2;
        }
        for(int v=0;v<trucks;v++)loc[v]=rand()%SIZE;
        int done=assign(jobs,count,loc,trucks,SIZE,dist,0,tasks);
        int used=0,consumed=0,cost=0;
        for(int j=0;j<done;j++){
            Task t=tasks[j];
            if(used&(1<<t.truck)||consumed&(1<<t.from)||t.drop>29)return 2;
            used|=1<<t.truck;consumed|=1<<t.from;
            cost+=jobs[t.from].priority-t.meters/100;
        }
        if(cost!=brute(jobs,count,0,trucks,(1<<count)-1,loc,dist))return 3;
    }
    puts("1000 assignment problems matched exhaustive enumeration.");
    return 0;
}
