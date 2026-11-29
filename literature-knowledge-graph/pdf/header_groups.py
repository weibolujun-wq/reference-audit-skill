"""Read grouped table headings when horizontal underlines physically delimit them."""
from layout import center, rect, row_bands
from statistics import median


def enriched_table(table, segments, lines):
    left,top,right,bottom=table['bbox'];width=right-left
    region=[l for l in lines if left<=center(l['bbox'])[0]<=right and top<center(l['bbox'])[1]<bottom]
    if not region:return
    rules=[(x,x1,y) for x,x1,y in segments if x>=left-2 and x1<=right+2 and top+2<y<bottom-1]
    full=[y for x,x1,y in rules if x1-x>.91*width]
    if not full:return
    divider=min(full)
    partial=[r for r in rules if r[2]<divider-1 and .12*width<r[1]-r[0]<.78*width]
    if len(partial)<2 or max(r[2] for r in partial)-min(r[2] for r in partial)>1.5:return
    partial.sort()
    if any(a[1]>=b[0] for a,b in zip(partial,partial[1:])) or partial[0][0]-left<.12*width:return
    groups=[]; leaves=[]
    label={'title':'','index':0,'x':left}
    leaves.append(label)
    for x0,x1,y in partial:
        matched=[l for l in region if x0<=center(l['bbox'])[0]<=x1]
        parents=[l for l in matched if center(l['bbox'])[1]<y]
        children=sorted((l for l in matched if y<center(l['bbox'])[1]<divider),key=lambda l:l['bbox'][0])
        if len(parents)!=1 or not 2<=len(children)<=8:return
        group={'title':parents[0]['text'],'bbox':parents[0]['bbox'],'x0':x0,'x1':x1,'columns':[]}
        for c in children:
            leaf={'title':c['text'],'x':center(c['bbox'])[0],'index':len(leaves),'bbox':c['bbox'],'group':group['title']}
            group['columns'].append(leaf);leaves.append(leaf)
        groups.append(group)
    left_heads=[l for l in region if center(l['bbox'])[0]<partial[0][0] and center(l['bbox'])[1]<divider]
    if len(left_heads)!=1:return
    label.update(title=left_heads[0]['text'],bbox=left_heads[0]['bbox'])
    body=[l for l in region if center(l['bbox'])[1]>divider]
    if not body:return
    h=median(l['bbox'][3]-l['bbox'][1] for l in body)
    def make_cell(line,idx,span=1):
        c={'text':line['text'],'bbox':line['bbox'],'column':idx+1,'colspan':span,'rowspan':1}
        if 'spans' in line:c['spans']=line['spans']
        return c
    header=[None]*len(leaves);header[0]=make_cell(left_heads[0],0)
    for group in groups:
        i=group['columns'][0]['index']
        header[i]={'text':group['title'],'bbox':group['bbox'],'column':i+1,'colspan':len(group['columns']),'rowspan':1}
    subhead=[None]+[{'text':l['title'],'bbox':l['bbox'],'column':l['index']+1,'colspan':1,'rowspan':1} for l in leaves[1:]]
    grid=[header,subhead]
    for band in row_bands(body,max(1.5,h*.45)):
        row=[None]*len(leaves)
        for line in band:
            x=center(line['bbox'])[0];idx=0;span=1
            if x>=groups[0]['x0']-2:
                eligible=[g for g in groups if g['x0']-2<=x<=g['x1']+2]
                if len(eligible)!=1:return
                g=eligible[0];cols=g['columns'];idx=min(cols,key=lambda c:abs(c['x']-x))['index']
                # A single centered entry between two anchors may apply to both subcolumns.
                if len(cols)==2 and abs(x-(cols[0]['x']+cols[1]['x'])/2)<.13*(cols[1]['x']-cols[0]['x']) and sum(g['x0']<=center(q['bbox'])[0]<=g['x1'] for q in band)==1:
                    idx=cols[0]['index'];span=2
            if row[idx] is not None:return
            row[idx]=make_cell(line,idx,span)
            if span>1:row[idx]['span_basis']='centered within underlined group; verify shared scope visually'
        grid.append(row)
    table.update(rows=grid,method='underlined_column_groups',column_groups=groups,
                 review='Group boundaries come from original rules. Verify centered values and any empty subcolumns against the PDF.')
