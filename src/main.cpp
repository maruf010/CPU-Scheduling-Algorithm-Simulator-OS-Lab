#include <algorithm>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <queue>
#include <climits>
#include <string>
#include <vector>

using namespace std;

struct Process {
    string id;
    int arrival = 0, burst = 1, priority = 1;
};
struct Segment { string id; int start, end; };
struct Result {
    string name;
    vector<Segment> gantt;
    vector<int> completion, turnaround, waiting, response;
    double avgWT = 0, avgTAT = 0, avgRT = 0, utilization = 0, throughput = 0;
    int contextSwitches = 0, finishTime = 0;
};

vector<Process> processes;

bool validProcess(const Process& p) {
    if (p.id.empty() || p.arrival < 0 || p.burst <= 0 || p.priority <= 0) return false;
    string upper = p.id;
    for (char& ch : upper) ch = (char)toupper((unsigned char)ch);
    return upper != "IDLE";
}
void addSegment(vector<Segment>& g, const string& id, int t) {
    if (!g.empty() && g.back().id == id && g.back().end == t) g.back().end++;
    else g.push_back({id, t, t + 1});
}
void addWholeSegment(vector<Segment>& g, const string& id, int start, int end) {
    if (end <= start) return;
    if (!g.empty() && g.back().id == id && g.back().end == start) g.back().end = end;
    else g.push_back({id, start, end});
}
void calculateMetrics(Result& r, const vector<Process>& ps, const vector<int>& firstStart) {
    int n = (int)ps.size();
    r.completion.resize(n); r.turnaround.resize(n); r.waiting.resize(n); r.response.resize(n);
    long long sumWT=0, sumTAT=0, sumRT=0;
    int busy=0; r.finishTime=0;
    for (const auto& s : r.gantt) {
        if (s.id != "IDLE") busy += s.end-s.start;
        r.finishTime = max(r.finishTime, s.end);
    }
    for (int i=0;i<n;i++) {
        int ct=0;
        for (const auto& s:r.gantt) if (s.id==ps[i].id) ct=max(ct,s.end);
        r.completion[i]=ct;
        r.turnaround[i]=ct-ps[i].arrival;
        r.waiting[i]=r.turnaround[i]-ps[i].burst;
        r.response[i]=firstStart[i]-ps[i].arrival;
        sumWT+=r.waiting[i]; sumTAT+=r.turnaround[i]; sumRT+=r.response[i];
    }
    if(n) { r.avgWT=(double)sumWT/n; r.avgTAT=(double)sumTAT/n; r.avgRT=(double)sumRT/n; }
    if(r.finishTime>0) { r.utilization=100.0*busy/r.finishTime; r.throughput=(double)n/r.finishTime; }
    string previous="";
    for(const auto& s:r.gantt) {
        if(s.id!="IDLE") { if(!previous.empty() && previous!=s.id) r.contextSwitches++; previous=s.id; }
        else previous="";
    }
}

Result runNonPreemptive(const vector<Process>& ps, const string& mode) {
    Result r; r.name=mode; int n=(int)ps.size(), done=0, t=0;
    vector<bool> used(n,false); vector<int> first(n,-1);
    while(done<n) {
        int pick=-1;
        for(int i=0;i<n;i++) if(!used[i] && ps[i].arrival<=t) {
            if(pick==-1) pick=i;
            else {
                bool better=false;
                if(mode=="FCFS") better = ps[i].arrival<ps[pick].arrival || (ps[i].arrival==ps[pick].arrival && ps[i].id<ps[pick].id);
                else if(mode=="SJF") better = ps[i].burst<ps[pick].burst || (ps[i].burst==ps[pick].burst && (ps[i].arrival<ps[pick].arrival || (ps[i].arrival==ps[pick].arrival && ps[i].id<ps[pick].id)));
                else better = ps[i].priority<ps[pick].priority || (ps[i].priority==ps[pick].priority && (ps[i].arrival<ps[pick].arrival || (ps[i].arrival==ps[pick].arrival && ps[i].id<ps[pick].id)));
                if(better) pick=i;
            }
        }
        if(pick==-1) {
            int next=INT_MAX; for(int i=0;i<n;i++) if(!used[i]) next=min(next,ps[i].arrival);
            addWholeSegment(r.gantt,"IDLE",t,next); t=next; continue;
        }
        used[pick]=true; first[pick]=t; addWholeSegment(r.gantt,ps[pick].id,t,t+ps[pick].burst); t+=ps[pick].burst; done++;
    }
    calculateMetrics(r,ps,first); return r;
}

Result runPreemptive(const vector<Process>& ps, bool priorityMode) {
    Result r; r.name=priorityMode?"Priority Preemptive":"SRTF";
    int n=(int)ps.size(), done=0, t=0; vector<int> rem(n), first(n,-1);
    for(int i=0;i<n;i++) rem[i]=ps[i].burst;
    while(done<n) {
        int pick=-1;
        for(int i=0;i<n;i++) if(rem[i]>0 && ps[i].arrival<=t) {
            if(pick==-1) pick=i;
            else {
                int a=priorityMode?ps[i].priority:rem[i], b=priorityMode?ps[pick].priority:rem[pick];
                if(a<b || (a==b && (ps[i].arrival<ps[pick].arrival || (ps[i].arrival==ps[pick].arrival && ps[i].id<ps[pick].id)))) pick=i;
            }
        }
        if(pick==-1) { addSegment(r.gantt,"IDLE",t); t++; continue; }
        if(first[pick]==-1) first[pick]=t;
        addSegment(r.gantt,ps[pick].id,t); rem[pick]--; t++;
        if(rem[pick]==0) done++;
    }
    calculateMetrics(r,ps,first); return r;
}

Result runRoundRobin(const vector<Process>& ps, int quantum) {
    Result r; r.name="Round Robin"; int n=(int)ps.size(), done=0, t=0;
    vector<int> rem(n), first(n,-1); vector<bool> inQueue(n,false);
    for(int i=0;i<n;i++) rem[i]=ps[i].burst;
    queue<int> q;
    auto addArrivals=[&]() { vector<int> arrived; for(int i=0;i<n;i++) if(!inQueue[i] && rem[i]>0 && ps[i].arrival<=t) arrived.push_back(i); sort(arrived.begin(),arrived.end(),[&](int a,int b){if(ps[a].arrival!=ps[b].arrival)return ps[a].arrival<ps[b].arrival;return ps[a].id<ps[b].id;}); for(int x:arrived){q.push(x);inQueue[x]=true;} };
    while(done<n) {
        addArrivals();
        if(q.empty()) { int next=INT_MAX; for(int i=0;i<n;i++) if(rem[i]>0) next=min(next,ps[i].arrival); if(next==INT_MAX) break; if(t<next){addWholeSegment(r.gantt,"IDLE",t,next);t=next;} addArrivals(); }
        if(q.empty()) continue;
        int x=q.front(); q.pop(); int run=min(quantum,rem[x]);
        if(first[x]==-1) first[x]=t;
        for(int k=0;k<run;k++) { addSegment(r.gantt,ps[x].id,t); t++; rem[x]--; addArrivals(); }
        if(rem[x]==0) done++; else q.push(x);
    }
    calculateMetrics(r,ps,first); return r;
}

void printGantt(const Result& r) {
    cout << "\nGantt Chart - " << r.name << "\n";
    for(const auto& s:r.gantt) cout << "| " << s.id << " ";
    cout << "|\n";
    if(!r.gantt.empty()) { cout << r.gantt.front().start; for(const auto& s:r.gantt) cout << setw((int)s.id.size()+3) << s.end; cout << "\n"; }
}
void printResult(const Result& r, const vector<Process>& ps) {
    printGantt(r);
    cout << "\nProcess\tAT\tBT\tPriority\tCT\tTAT\tWT\tRT\n";
    for(int i=0;i<(int)ps.size();i++) cout<<ps[i].id<<'\t'<<ps[i].arrival<<'\t'<<ps[i].burst<<'\t'<<ps[i].priority<<'\t'<<r.completion[i]<<'\t'<<r.turnaround[i]<<'\t'<<r.waiting[i]<<'\t'<<r.response[i]<<'\n';
    cout<<fixed<<setprecision(2)<<"\nAverage Waiting Time: "<<r.avgWT<<"\nAverage Turnaround Time: "<<r.avgTAT<<"\nAverage Response Time: "<<r.avgRT<<"\nCPU Utilization: "<<r.utilization<<"%\nThroughput: "<<r.throughput<<" process/unit time\nContext Switches: "<<r.contextSwitches<<"\n";
}
void displayProcesses() {
    if(processes.empty()){cout<<"No processes available.\n";return;}
    cout<<"\nID\tArrival\tBurst\tPriority\n";
    for(const auto&p:processes) cout<<p.id<<'\t'<<p.arrival<<'\t'<<p.burst<<'\t'<<p.priority<<'\n';
}
bool readProcess(Process& p) {
    cout<<"Process ID (example P1): "; cin>>p.id;
    cout<<"Arrival Time (>=0): "; cin>>p.arrival;
    cout<<"Burst Time (>0): "; cin>>p.burst;
    cout<<"Priority (>0; smaller number means higher priority): "; cin>>p.priority;
    if(!cin){cin.clear();cin.ignore(numeric_limits<streamsize>::max(),'\n');cout<<"Invalid input type.\n";return false;}
    if(!validProcess(p)){cout<<"Invalid values. Arrival must be >=0; burst and priority must be >0.\n";return false;}
    for(const auto& old:processes) if(old.id==p.id){cout<<"Process ID already exists.\n";return false;}
    return true;
}
void addProcess(){Process p;if(readProcess(p)){processes.push_back(p);cout<<"Process added.\n";}}
void editProcess(){string id;cout<<"Enter ID to edit: ";cin>>id;for(auto&p:processes)if(p.id==id){Process temp=p;cout<<"Enter new Arrival, Burst and Priority: ";cin>>temp.arrival>>temp.burst>>temp.priority;if(cin && validProcess(temp)){p=temp;cout<<"Updated.\n";}else{cin.clear();cin.ignore(numeric_limits<streamsize>::max(),'\n');cout<<"Invalid values; unchanged.\n";}return;}cout<<"Process not found.\n";}
void deleteProcess(){string id;cout<<"Enter ID to delete: ";cin>>id;auto it=find_if(processes.begin(),processes.end(),[&](const Process&p){return p.id==id;});if(it==processes.end())cout<<"Process not found.\n";else{processes.erase(it);cout<<"Deleted.\n";}}
void saveScenario(){string file;cout<<"File name (example scenario.txt): ";cin>>file;ofstream out(file);if(!out){cout<<"Could not create file.\n";return;}out<<processes.size()<<'\n';for(const auto&p:processes)out<<p.id<<' '<<p.arrival<<' '<<p.burst<<' '<<p.priority<<'\n';cout<<"Scenario saved to "<<file<<"\n";}
void loadScenario(){string file;cout<<"File name to open: ";cin>>file;ifstream in(file);if(!in){cout<<"File not found.\n";return;}int n;if(!(in>>n)||n<0||n>10000){cout<<"Invalid scenario file.\n";return;}vector<Process> temp;for(int i=0;i<n;i++){Process p;if(!(in>>p.id>>p.arrival>>p.burst>>p.priority)||!validProcess(p)){cout<<"Invalid data in file. Nothing loaded.\n";return;}for(const auto&x:temp)if(x.id==p.id){cout<<"Duplicate ID in file. Nothing loaded.\n";return;}temp.push_back(p);}processes=temp;cout<<"Scenario loaded.\n";}
void runMenu() {
    if(processes.empty()){cout<<"Add or load processes first.\n";return;}
    cout<<"\n1. FCFS\n2. SJF (Non-preemptive)\n3. SRTF\n4. Priority (Non-preemptive)\n5. Priority (Preemptive)\n6. Round Robin\nChoice: ";int c;cin>>c;
    Result r;
    switch(c){case 1:r=runNonPreemptive(processes,"FCFS");break;case 2:r=runNonPreemptive(processes,"SJF");break;case 3:r=runPreemptive(processes,false);break;case 4:r=runNonPreemptive(processes,"Priority Non-preemptive");break;case 5:r=runPreemptive(processes,true);break;case 6:{int q;cout<<"Time Quantum (>0): ";cin>>q;if(!cin||q<=0){cin.clear();cin.ignore(numeric_limits<streamsize>::max(),'\n');cout<<"Invalid quantum.\n";return;}r=runRoundRobin(processes,q);break;}default:cout<<"Invalid choice.\n";return;}
    printResult(r,processes);
}
void compareAll(){if(processes.empty()){cout<<"Add or load processes first.\n";return;}vector<Result> all;all.push_back(runNonPreemptive(processes,"FCFS"));all.push_back(runNonPreemptive(processes,"SJF"));all.push_back(runPreemptive(processes,false));all.push_back(runNonPreemptive(processes,"Priority Non-preemptive"));all.push_back(runPreemptive(processes,true));all.push_back(runRoundRobin(processes,2));cout<<"\nAlgorithm\tAvg WT\tAvg TAT\tCPU Util %\n";for(const auto&r:all)cout<<r.name<<'\t'<<fixed<<setprecision(2)<<r.avgWT<<'\t'<<r.avgTAT<<'\t'<<r.utilization<<'\n';cout<<"Round Robin comparison uses a default quantum of 2.\n";}

int main(){
    while(true){
        cout<<"\n========== CPU SCHEDULING ALGORITHM SIMULATOR ==========\n";
        cout<<"1. Add Process\n2. Display Processes\n3. Edit Process\n4. Delete Process\n5. Run Scheduling Algorithm\n6. Compare All Algorithms\n7. Save Scenario\n8. Load Scenario\n9. Exit\nEnter choice: ";
        int choice;if(!(cin>>choice)){cin.clear();cin.ignore(numeric_limits<streamsize>::max(),'\n');cout<<"Please enter a number.\n";continue;}
        switch(choice){case 1:addProcess();break;case 2:displayProcesses();break;case 3:editProcess();break;case 4:deleteProcess();break;case 5:runMenu();break;case 6:compareAll();break;case 7:saveScenario();break;case 8:loadScenario();break;case 9:cout<<"Thank you for using the simulator.\n";return 0;default:cout<<"Invalid choice. Try again.\n";}
    }
}
