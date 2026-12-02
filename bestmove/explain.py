"""Grounded, post-submission chess explanations. No new engine search."""
import chess
from . import core
from .lesson import lesson_report

VALUES={chess.PAWN:1,chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9,chess.KING:0}

def material(board,color):
    return sum(VALUES[p.piece_type]*(1 if p.color==color else -1) for p in board.piece_map().values())

def facts_for_line(board, entry):
    if not entry: return None
    b=board.copy(stack=False)
    actor=b.turn
    start=material(b,actor)
    center=[chess.D4,chess.E4,chess.D5,chess.E5]
    def center_count(pos): return sum(bool(pos.attackers(actor,s)) or bool(pos.piece_at(s) and pos.piece_at(s).color==actor) for s in center)
    steps=[]
    for i, stored in enumerate(entry.get('pv',[])[:10]):
        try:
            m=b.parse_uci(stored['uci'])
        except (ValueError,KeyError): break
        if i==0 and m.uci()!=entry['uci']: break
        if not m or m not in b.legal_moves: break
        piece=b.piece_at(m.from_square)
        victim=b.piece_at(m.to_square)
        if b.is_en_passant(m): victim=chess.Piece(chess.PAWN,not b.turn)
        item={'ply':i+1,'san':b.san(m),'uci':m.uci(),'side':'you' if b.turn==actor else 'opponent','piece':chess.piece_name(piece.piece_type),'from':chess.square_name(m.from_square),'to':chess.square_name(m.to_square),'capture':chess.piece_name(victim.piece_type) if victim else None,'castle':b.is_castling(m),'promotion':chess.piece_name(m.promotion) if m.promotion else None}
        previous_center=center_count(b)
        previous_attacks=set(b.attacks(m.from_square))
        previously_in_check=b.is_check()
        home_rank=0 if actor==chess.WHITE else 7
        developing=(b.turn==actor and piece.piece_type in (chess.KNIGHT,chess.BISHOP) and chess.square_rank(m.from_square)==home_rank and chess.square_rank(m.to_square)!=home_rank)
        b.push(m)
        # Record observable threats, not guesses about the engine's intentions.
        moved=b.piece_at(m.to_square)
        new_attacks=set(b.attacks(m.to_square))-previous_attacks if moved else set()
        threats=[]
        if item['side']=='you':
            for square in sorted(new_attacks):
                target=b.piece_at(square)
                if target and target.color!=actor and target.piece_type!=chess.KING:
                    threats.append({'piece':chess.piece_name(target.piece_type),'square':chess.square_name(square),'value':VALUES[target.piece_type]})
        item.update(new_attacks=threats,escaped_check=previously_in_check,develops=developing,center_change=center_count(b)-previous_center, check=b.is_check(),mate=b.is_checkmate(),material_change=material(b,actor)-start)
        steps.append(item)
    return {'san':entry['san'],'uci':entry['uci'],'cp':entry.get('cp'),'mate':entry.get('mate'),'expectation':entry['expectation'],'steps':steps}

def explain(fen, analysis, move):
    board=chess.Board(fen)
    best=analysis[0]
    chosen=next((m for m in analysis if m['uci']==move),None)
    good=facts_for_line(board,best)
    picked=facts_for_line(board,chosen)
    score=core.points(best,chosen) if chosen else 0
    verdict=core.move_grade(best,chosen)
    loss=core.expected_loss(best,chosen)
    evidence=[]
    def add(id,category,text): evidence.append({'id':id,'category':category,'text':text})
    if not chosen:
        add('score','evaluation','No move was submitted. The engine preferred '+best['san']+'.')
    elif chosen['uci']==best['uci']:
        add('score','evaluation','You found the engine’s top-ranked move, '+best['san']+'.')
    elif verdict=='Excellent':
        add('score','evaluation',chosen['san']+' is effectively equivalent to '+best['san']+' under the scoring tolerance. It is an excellent alternative; there is no need to invent a mistake.')
    else:
        add('score','evaluation',f"{chosen['san']} was graded {verdict.lower()}. The engine prefers {best['san']}.")
    if chosen and chosen['uci']!=best['uci']:
        add('expected-loss','evaluation',f'The move reduces the engine’s estimated expected result by {loss:.1f} percentage points relative to the top choice. The expected result counts a win as 1 and a draw as 0.5.')
    for prefix, title, branch in [('best','Engine line',good),('chosen','Your line',picked)]:
        if not branch or not branch['steps'] or (prefix=='chosen' and chosen['uci']==best['uci']): continue
        steps=branch['steps']
        add(prefix+'-pv','continuation',title+': '+' '.join(s['san'] for s in steps[:6])+'. This is one engine-predicted continuation, not a forced sequence unless proven.')
        if branch['mate'] is not None:
            m=branch['mate']
            add(prefix+'-mate','tactics',title+f': the stored engine reports '+(f'a forced mate in {m} for your side.' if m>0 else f'a forced mate against your side in {abs(m)}.'))
        first=steps[0]
        if first['castle']: add(prefix+'-castle','king safety',title+': '+first['san']+' castles, relocating the king and rook.')
        if first['check']: add(prefix+'-check','tactics',title+': '+first['san']+' gives check, requiring a legal response to the check.')
        if first['capture']: add(prefix+'-capture','material',title+': '+first['san']+' captures a '+first['capture']+'.')
        if first['promotion']: add(prefix+'-promotion','material',title+': '+first['san']+' promotes the pawn to a '+first['promotion']+'.')
        if len(steps)>1:
            reply=steps[1]
            msg=title+': the engine’s suggested reply is '+reply['san']
            if reply['capture']: msg+=', capturing a '+reply['capture']
            if reply['check']: msg+=' and giving check' if reply['capture'] else ', giving check'
            add(prefix+'-reply','defense',msg+'.')
        captures=[s for s in steps[1:6] if s['capture'] or s['promotion']]
        if captures:
            add(prefix+'-exchanges','material',title+': in the displayed line, '+ '; '.join(s['san']+' ('+s['side']+')'+(' captures a '+s['capture'] if s['capture'] else ' promotes') for s in captures)+'.')
    if picked and picked['uci']!=good['uci']:
        count=min(len(picked['steps']),len(good['steps']),6)
        if count>=2:
            a=good['steps'][count-1]['material_change']; b=picked['steps'][count-1]['material_change']
            if a!=b: add('material-compare','material',f'After {count} plies of the stored continuations, the engine line changes your material balance by {a:+d}, versus {b:+d} for your line (pawn units). This is a line comparison, not a proof of the full evaluation.')
        if best.get('mate') is not None and best['mate']>0 and not (chosen.get('mate') is not None and chosen['mate']>0):
            add('mate-loss','tactics','The engine found a forced mate with its preferred move but did not report one for your move at the stored search budget.')
    add('limits','evaluation','Engine rankings depend on the stored search budget. The continuations show concrete consequences, but an exact strategic reason is not always identifiable from them.')
    summary,humanized,lesson=lesson_report(board,best,chosen,verdict)
    for branch in lesson:
        if branch['steps']:
            pivot=branch['steps'][branch['pivot']-1]
            add('lesson-'+branch['label'].lower().replace(' ','-'),'tactics',branch['label']+': '+pivot['san']+' — '+pivot['text'])
    return {'score':score,'best':good,'chosen':picked,'evidence':evidence,'summary':summary,'humanized':humanized,'grade':verdict,'expected_loss':loss,'lesson':lesson}

def intent(question):
    import re
    words=set(re.findall(r"[a-z]+",question.lower()))
    for keys,category in [
        ({'mate','checkmate','check','tactic','tactics','fork','pin','sacrifice'},'tactics'),
        ({'material','capture','captures','exchange','queen','rook','pawn','piece','pieces','lose','lost'},'material'),
        ({'king','castle','castling','safety'},'king safety'),
        ({'reply','respond','response','defend','defense','defence','threat','threats','opponent'},'defense'),
        ({'line','moves','variation','continuation','sequence','next'},'continuation'),
        ({'score','eval','evaluation','points','rank','equal','equivalent'},'evaluation')]:
        if words & keys: return category
    return 'general'

def coach_text(report, question, order=None):
    """Constrained natural-language generation from verified evidence."""
    focus=intent(question)
    facts={e['id']:e for e in report['evidence']}
    preferred=[e['id'] for e in report['evidence'] if e['category']==focus and e['id'] not in ('score','limits')]
    fallback=[e['id'] for e in report['evidence'] if e['id'] not in ('score','limits')]
    priority=[x for x in ['lesson-your-move','lesson-best-move','best-pv','chosen-pv','chosen-reply','material-compare','best-reply'] if x in facts]
    selected=order or list(dict.fromkeys(preferred+priority+fallback))
    ids=list(dict.fromkeys(['score']+selected[:5]+['limits']))
    paragraphs=[facts[x]['text'] for x in ids if x in facts]
    if focus!='general' and not preferred and focus!='evaluation':
        paragraphs.insert(1,'The stored lines do not establish a specific explanation for that aspect. Here is what the engine evidence does show.')
    return {'focus':focus,'text':'\n\n'.join(paragraphs),'evidence_ids':[x for x in ids if x in facts]}

