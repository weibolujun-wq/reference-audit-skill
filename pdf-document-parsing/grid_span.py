"""Translate measured cell edges into grid indices; ambiguous edges stay unresolved."""
def span(box, xs, ys, tol=1.0):
    indexes=[]
    for value,axis in zip(box,(xs,ys,xs,ys)):
        matches=[i for i,pos in enumerate(axis) if abs(value-pos)<=tol]
        if len(matches)!=1:return None
        indexes.append(matches[0])
    left,top,right,bottom=indexes
    if right<=left or bottom<=top:return None
    return top,left,bottom-top,right-left
