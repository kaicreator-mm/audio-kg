"""Bounded native half-open overlap join, preserving Cartesian output order."""
import heapq
def pairs(intervals,targets,*,max_checks=5_000_000):
    if len(intervals)>4096 or len(targets)>12000 or type(max_checks) is not int or not 0<max_checks<=5_000_000:
        raise ValueError("geometry join budget")
    def bound(x,point=False):
        a,b=x
        if type(a) is not int or a<0 or (b is None and not point) or (b is not None and (type(b) is not int or b<=a)):
            raise ValueError("geometry join support")
        return a,a+1 if b is None else b
    iv=[bound(x) for x in intervals];tv=[bound(x,True) for x in targets]
    order=sorted(range(len(tv)),key=lambda i:(tv[i][0],i))
    todo=sorted(range(len(iv)),key=lambda i:(iv[i][0],i))
    active=set();heap=[];cursor=0;checks=0;found=[[] for _ in iv]
    for i in todo:
        a,b=iv[i]
        while cursor<len(order) and tv[order[cursor]][0]<b:
            k=order[cursor];cursor+=1
            if tv[k][1]>a:active.add(k);heapq.heappush(heap,(tv[k][1],k))
        while heap and heap[0][0]<=a:
            _,k=heapq.heappop(heap);active.remove(k)
        checks+=len(active)
        if checks>max_checks:raise ValueError("geometry join check budget")
        found[i]=sorted(k for k in active if tv[k][0]<b)
    return [(i,k) for i,ks in enumerate(found) for k in ks],checks
