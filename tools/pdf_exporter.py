"""Compact, paginated PDF reports. No source execution or shared files."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from tools.exporter import envelope, scalar, label

NAVY = colors.HexColor('#172B49')
BLUE = colors.HexColor('#255A86')
INK = colors.HexColor('#26364A')
MUTED = colors.HexColor('#526477')
PALE = colors.HexColor('#F1F5F9')
LINE = colors.HexColor('#D7E1EA')
WIDTH = A4[0] - 80 - 12  # document margins plus frame padding
STATUS = {'pass':'#12634B','fail':'#A12626','not_checked':'#526477',
          'high':'#A12626','critical':'#A12626','medium':'#95520C','low':'#526477'}


def _safe(value):
    return escape(scalar(value).encode('cp1252', errors='backslashreplace').decode('cp1252')).replace('\n','<br/>')


def export_pdf(result, metadata=None):
    payload = envelope(result, metadata)
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=40, rightMargin=40,
                            topMargin=47, bottomMargin=43, title='AI Engineering Reviewer | Static analysis report')
    styles = {
        'title': ParagraphStyle('Title', fontName='Helvetica-Bold', fontSize=24, leading=28, textColor=NAVY, spaceAfter=9),
        'h': ParagraphStyle('Heading', fontName='Helvetica-Bold', fontSize=13, leading=16, textColor=BLUE, spaceBefore=9, spaceAfter=5, keepWithNext=True),
        'body': ParagraphStyle('Body', fontName='Helvetica', fontSize=9, leading=12, textColor=INK, spaceAfter=4, splitLongWords=True),
        'small': ParagraphStyle('Small', fontName='Helvetica', fontSize=8, leading=10.5, textColor=MUTED, spaceAfter=3, splitLongWords=True),
        'cell': ParagraphStyle('Cell', fontName='Helvetica', fontSize=8.5, leading=11, textColor=INK, splitLongWords=True),
        'th': ParagraphStyle('TableHeader', fontName='Helvetica-Bold', fontSize=8.5, leading=11, textColor=colors.white, splitLongWords=True),
        'score': ParagraphStyle('Score', fontName='Helvetica-Bold', fontSize=26, leading=30, textColor=NAVY),
        'finding': ParagraphStyle('Finding', fontName='Helvetica', fontSize=9, leading=12, textColor=INK, spaceAfter=3, splitLongWords=True, keepWithNext=True),
        'code': ParagraphStyle('Code', fontName='Courier', fontSize=9, leading=12, textColor=INK, splitLongWords=True),
    }
    story = []
    def p(value, style='body', raw=False):
        return Paragraph(value if raw else _safe(value), styles[style])
    def add(value, style='body', raw=False):
        story.append(p(value, style, raw))
    def heading(value): add(value, 'h')
    def kv(key, value, style='body'):
        add('<b>'+_safe(key)+':</b> '+_safe(value), style, True)
    def status(value):
        key = str(value).lower()
        return '<font color="'+STATUS.get(key,'#26364A')+'"><b>'+_safe(key.replace('_',' ').upper())+'</b></font>'
    def table(headers, rows, fractions):
        cells = [[p(h,'th') for h in headers]] + [[v if isinstance(v,Paragraph) else p(v,'cell') for v in row] for row in rows]
        t = Table(cells, colWidths=[WIDTH*f for f in fractions], repeatRows=1, splitByRow=1, splitInRow=1, hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PALE]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),('LINEBELOW',(0,-1),(-1,-1),.5,LINE)]))
        story.extend([t,Spacer(1,5)])
    def get(review, kind, title=None):
        return next((c for c in review['components'] if c.get('type')==kind and (title is None or c.get('title')==title)),{})
    def score(review): return get(review,'score_card')
    def extras(value):
        # Unknown future fields stay visible rather than silently disappearing.
        if isinstance(value,dict):
            for k,v in value.items():
                if isinstance(v,(list,dict)): heading(label(k)); extras(v)
                else: kv(label(k),v,'small')
        elif isinstance(value,list):
            for v in value: extras(v)
        else: add(value,'small')
    def finding(f, prefix=''):
        loc=f.get('location') or {}; line=loc.get('line') if isinstance(loc,dict) else loc
        title=prefix+str(f.get('title','Finding'))
        text='<b>'+_safe(title)+'</b> &nbsp; '+status(f.get('severity','unknown'))
        if line is not None: text+=' &nbsp; | Line '+_safe(line)
        detail=[]
        for k in ('reason','impact','recommendation'):
            if f.get(k): detail.append('<b>'+label(k)+':</b> '+_safe(f[k]))
        add(text,'finding' if detail else 'body',True)
        if detail: add(' &nbsp; '.join(detail),'small',True)
        unknown={k:v for k,v in f.items() if k not in ('title','severity','location','reason','impact','recommendation','category')}
        if unknown: extras(unknown)
    def detail_review(review, title, separate_advice=False):
        add(title,'title')
        s=score(review); metrics=get(review,'metric_card').get('data',{}); comp=get(review,'complexity_card')
        kv('Score',f"{s.get('overall','N/A')}/100 | {s.get('verdict','Not available')} | Rubric {s.get('scoring_version','N/A')}")
        if metrics:
            add('  |  '.join(f'{label(k)}: {scalar(v)}' for k,v in metrics.items()),'small')
        if comp:
            kv('Complexity',f"Cyclomatic {comp.get('cyclomatic_max','N/A')}  |  Cognitive {comp.get('cognitive_max','N/A')}  |  {comp.get('verdict','N/A')}",'small')
            if comp.get('note'): add(comp['note'],'small')
            scopes={}
            for metric in ('cyclomatic','cognitive'):
                for item in comp.get('per_function_'+metric,[]) or []:
                    key=(item.get('name','?'),item.get('line','?'))
                    scopes.setdefault(key,{})[metric]=item.get('value','N/A')
            if scopes: table(['Scope','Line','Cyclomatic','Cognitive'],[[n,l,v.get('cyclomatic','N/A'),v.get('cognitive','N/A')] for (n,l),v in scopes.items()],[.52,.12,.18,.18])
        heading('Static findings')
        any_found=False
        for c in review['components']:
            if c.get('type') in ('finding_list','complexity_card'):
                fs=c.get('findings',[]) or []
                if c.get('title')=='Maintainability' and 'docstring_coverage_pct' in c: kv('Documentation coverage',c['docstring_coverage_pct'],'small')
                if not fs: add(c.get('title','Analysis')+': none reported','small')
                for f in fs: finding(f); any_found=True
        if not any_found: add('No findings reported within the analysis scope.','small')
        rules=get(review,'rule_check_card')
        if rules:
            heading('Company policy')
            add(f"{rules.get('rules_checked','?')} checked  |  {rules.get('rules_passed','?')} passed  |  {rules.get('rules_failed','?')} failed  |  {rules.get('rules_not_checked',0)} not checked",'small')
            rows=[]
            for r in rules.get('results',[]) or []:
                rows.append([r.get('rule',''),r.get('threshold',''),p(status(r.get('status','unknown')),'cell',True)])
            if rows: table(['Rule','Threshold','Result'],rows,[.52,.25,.23])
        if not separate_advice: advice(review)
        for c in review['components']:
            if c.get('type') not in ('score_card','metric_card','complexity_card','finding_list','rule_check_card','ai_summary'):
                heading(c.get('title','Additional analysis')); extras({k:v for k,v in c.items() if k not in ('title','type')})
    def advice(review, title=None):
        if title: heading(title)
        rules=get(review,'rule_check_card')
        rule_findings=[f for r in rules.get('results',[]) or [] for f in r.get('findings',[]) or []]
        if rule_findings:
            kv('Policy violation details',len(rule_findings),'small')
            for f in rule_findings: finding(f)
        ai=get(review,'ai_summary')
        if ai:
            kv('AI reasoning & recommendations',str(ai.get('status','unknown')).replace('_',' '),'body')
            add('Model: '+scalar(ai.get('model')),'small')
            if ai.get('reason'): kv('Reason',ai['reason'],'small')
            if ai.get('summary'): add(ai['summary'])
            # AI priorities normally restate static findings; retain titles/severity without repeating prose.
            priorities=ai.get('priority_issues',[]) or []
            if priorities: add('AI priorities (details above where matched): '+ '; '.join(f"{f.get('title','Finding')} ({f.get('severity','unknown')})" for f in priorities),'small')
            for sug in ai.get('suggestions',[]) or []:
                add('<b>'+_safe(sug.get('area','Recommendation'))+':</b> '+_safe(sug.get('recommendation',''))+(' <i>('+_safe(sug['related_issue'])+')</i>' if sug.get('related_issue') else ''),'small',True)
    def code(title, source):
        heading(title)
        # Wrap long source lines explicitly, preserving all characters and visible indentation.
        import textwrap
        for number,line in enumerate(scalar(source).expandtabs(4).splitlines() or [''],1):
            escaped=line.encode('cp1252',errors='backslashreplace').decode('cp1252')
            parts=textwrap.wrap(escaped,width=84,replace_whitespace=False,drop_whitespace=False,break_long_words=True,break_on_hyphens=False) or ['']
            for index,part in enumerate(parts):
                prefix=f'{number:>4}  ' if index==0 else '      '
                add(escape(prefix+part).replace(' ','&nbsp;') or '&nbsp;','code',True)
    is_refactor=result['type']=='refactor_assessment'
    reviews=[result['original_review'],result['refactored_review']] if is_refactor else [result]
    add('Refactor assessment' if is_refactor else 'Engineering review','title')
    add('AI ENGINEERING REVIEWER  /  STATIC ANALYSIS','small')
    add('Exported: '+payload['exported_at']+'  |  Schema version: '+payload['schema_version'],'small')
    add('Language: '+scalar(reviews[0].get('language_label',reviews[0].get('language'))),'small')
    if metadata: extras(metadata)
    cards=[score(r) for r in reviews]
    scores=[c.get('overall','N/A') for c in cards]
    if is_refactor:
        v=result['validation']; delta=result.get('score_delta',v.get('score_delta','N/A'))
        table(['Original score','Candidate score','Score change'],[[p(str(scores[0])+'/100','score'),p(str(scores[1])+'/100','score'),p(('+' if isinstance(delta,(int,float)) and delta>0 else '')+str(delta),'score')]],[.34,.34,.32])
        kv('Assessment',str(v.get('status','unknown')).replace('_',' '))
    else: add(str(scores[0])+'/100','score')
    add('Heuristic scores are not proof of safety or correctness. Behavior preservation is not verified by static checks.','small')
    heading('Score breakdown')
    names=list(dict.fromkeys(x.get('name','Category') for c in cards for x in c.get('categories',[])))
    rows=[]
    for name in names:
        values=[]
        for c in cards:
            item=next((x for x in c.get('categories',[]) if x.get('name')==name),{})
            values.append(f"{item.get('score','N/A')} / 100  ({item.get('weight_pct','N/A')}% weight)" if item else 'Not evaluated')
        rows.append([name,*values])
    for k,title in [('weighted_score','Weighted score'),('score_cap','Score cap'),('scoring_version','Rubric'),('verdict','Verdict')]: rows.append([title,*[c.get(k,'N/A') for c in cards]])
    table(['Metric',*(['Original','Candidate'] if is_refactor else ['Result'])],rows,[.38,.31,.31] if is_refactor else [.5,.5])
    for i,c in enumerate(cards):
        if c.get('notes'): kv(('Original' if i==0 else 'Candidate')+' scoring notes' if is_refactor else 'Scoring notes','; '.join(map(str,c['notes'])),'small')
    if is_refactor:
        heading('Validation checks')
        kv('Behavior verified',v.get('behavior_verified',False),'small')
        checks=v.get('checks',[]) or []
        if checks: table(['Check','Status','Detail'],[[c.get('name',''),p(status(c.get('status','unknown')),'cell',True),c.get('detail','')] for c in checks],[.27,.19,.54])
        regen=v.get('regeneration',result.get('regeneration'))
        if regen: kv('Regeneration', '; '.join(f'{label(k)}: {scalar(x)}' for k,x in regen.items()) if isinstance(regen,dict) else regen,'small')
        story.append(PageBreak()); detail_review(reviews[0],'Original review',separate_advice=True)
        story.append(PageBreak()); detail_review(reviews[1],'Candidate review',separate_advice=True)
        story.append(PageBreak()); add('Policy findings & AI advice','title')
        advice(reviews[0],'Original review')
        advice(reviews[1],'Candidate review')
        story.append(PageBreak()); add('Source code','title')
        add('Submitted and generated source. Reports may contain confidential data; review before sharing.','small')
        code('Original code',result.get('original_code'))
        code('Refactored code',result.get('refactored_code'))
    else:
        detail_review(result,'Detailed review')
        if 'code' in result: code('Source code',result['code'])
    def page(canvas,doc):
        canvas.setStrokeColor(LINE); canvas.line(40,A4[1]-35,A4[0]-40,A4[1]-35)
        canvas.setFillColor(NAVY); canvas.setFont('Helvetica-Bold',9); canvas.drawString(40,A4[1]-26,'AI ENGINEERING REVIEWER')
        canvas.setFont('Helvetica',8); canvas.setFillColor(MUTED); canvas.drawRightString(A4[0]-40,A4[1]-26,'STATIC ANALYSIS REPORT')
        canvas.line(40,34,A4[0]-40,34); canvas.drawString(40,21,'Heuristic analysis | No submitted code executed'); canvas.drawRightString(A4[0]-40,21,f'Page {doc.page}')
    doc.build(story,onFirstPage=page,onLaterPages=page)
    return buffer.getvalue()
