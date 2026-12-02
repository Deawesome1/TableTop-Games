"""Board-derived, move-specific teaching; every demonstrated move is legally replayed."""
import chess

VALUES={chess.PAWN:1,chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9,chess.KING:0}
CENTER=(chess.D4,chess.E4,chess.D5,chess.E5)

def piece_at(board,sq):
    p=board.piece_at(sq)
    return chess.piece_name(p.piece_type) if p else None

def join_names(items):
    return ' and '.join(items) if len(items)<=2 else ', '.join(items[:-1])+', and '+items[-1]

def sq_name(sq):
    return chess.square_name(sq)

def controlled(board,color):
    return {s for s in CENTER if board.attackers(color,s) or (board.piece_at(s) and board.piece_at(s).color==color)}

def balance(board,color):
    return sum(VALUES[p.piece_type]*(1 if p.color==color else -1) for p in board.piece_map().values())

def attack_pairs(board,color):
    # Geometric attacks, not promises of legal captures (pinned pieces included).
    return {(s,t) for s,p in board.piece_map().items() if p.color==color
            for t in board.attacks(s) if board.piece_at(t) and board.piece_at(t).color!=color
            and board.piece_at(t).piece_type!=chess.KING}

def caption(board,move,after,actor):
    color=board.turn
    mine=color==actor
    owner='Your' if mine else 'Their'
    victim_sq=move.to_square
    if board.is_en_passant(move):
        victim_sq=chess.square(chess.square_file(move.to_square),chess.square_rank(move.from_square))
    victim=board.piece_at(victim_sq)
    piece=piece_at(board,move.from_square)
    san=board.san(move)
    src,dst=sq_name(move.from_square),sq_name(move.to_square)
    focus=[dst]
    if board.is_castling(move):
        text=owner+' king castles to '+dst+', and the rook moves to '+('f' if chess.square_file(move.to_square)==6 else 'd')+dst[1]+'.'
        return text,focus,30
    if victim:
        text=owner+' '+piece+' captures '+('their' if mine else 'your')+' '+chess.piece_name(victim.piece_type)+' on '+sq_name(victim_sq)
        focus.append(sq_name(victim_sq))
        weight=45+VALUES[victim.piece_type]*4
    else:
        text=owner+' '+piece+' moves from '+src+' to '+dst
        weight=5
    if move.promotion:
        text+=' and promotes to a '+chess.piece_name(move.promotion)
        weight=max(weight,65)
    if after.is_checkmate():
        return text+' — checkmate.',list(dict.fromkeys(focus+[sq_name(after.king(after.turn))])),100
    if after.is_check():
        text+=', giving check to the king on '+sq_name(after.king(after.turn))
        focus.append(sq_name(after.king(after.turn)))
        weight=max(weight,65)
    text+='.'
    # Compare attacks from the moved piece against the same piece on its old square,
    # and discover new lines from stationary pieces when a blocker moves away.
    before_pairs=attack_pairs(board,color)
    old_moved={t for s,t in before_pairs if s==move.from_square}
    new_pairs=attack_pairs(after,color)
    new=[(s,t) for s,t in new_pairs if ((s==move.to_square and t not in old_moved) or
          (s!=move.to_square and (s,t) not in before_pairs))]
    new.sort(key=lambda st:(-VALUES[after.piece_at(st[1]).piece_type],st))
    important=[(s,t) for s,t in new if VALUES[after.piece_at(t).piece_type]>=3]
    if important:
        s,t=important[0]
        attacker=piece_at(after,s)
        text+=' '+('Your' if mine else 'Their')+' '+attacker+' on '+sq_name(s)+' now attacks '+('their' if mine else 'your')+' '+piece_at(after,t)+' on '+sq_name(t)+'.'
        focus.extend([sq_name(s),sq_name(t)])
        weight=max(weight,35+VALUES[after.piece_at(t).piece_type]*3)
        # Only label a fork when two newly attacked valuable targets share an attacker.
        targets=[z for x,z in important if x==s]
        if len(targets)>1:
            t2=targets[1]
            text+=' It also attacks the '+piece_at(after,t2)+' on '+sq_name(t2)+'.'
            focus.append(sq_name(t2))
            weight=max(weight,75)
    elif not victim and not after.is_check():
        gained=sorted(controlled(after,color)-controlled(board,color))
        if gained:
            text+=' This adds control of '+join_names([sq_name(s) for s in gained])+'.'
            focus+=list(map(sq_name,gained))
            weight=max(weight,20)
        elif piece in ('knight','bishop') and chess.square_rank(move.from_square)==(0 if color else 7) and chess.square_rank(move.to_square)!=chess.square_rank(move.from_square):
            text+=' It brings that piece off the back rank.'
            weight=max(weight,18)
        else:
            # Show a concrete newly defended friendly piece when available.
            old=set(board.attacks(move.from_square))
            targets=[s for s in after.attacks(move.to_square) if s not in old and after.piece_at(s) and after.piece_at(s).color==color and after.piece_at(s).piece_type!=chess.KING]
            if targets:
                t=max(targets,key=lambda s:(VALUES[after.piece_at(s).piece_type],-s))
                text+=' It now defends the '+piece_at(after,t)+' on '+sq_name(t)+'.'
                focus.append(sq_name(t))
                weight=max(weight,15)
    # When a move opens an enemy attack or places a piece on an attacked square,
    # show the concrete liability as well as the attractive feature of the move.
    if mine and not after.is_check():
        enemies=attack_pairs(after,not color)-attack_pairs(board,not color)
        threats=sorted(enemies,key=lambda st:(-VALUES[after.piece_at(st[1]).piece_type],st))
        for source,target in threats:
            victim=after.piece_at(target)
            if VALUES[victim.piece_type]<3:continue
            legal_capture=any(m.from_square==source and m.to_square==target and after.is_capture(m) for m in after.legal_moves)
            if not legal_capture:continue
            text+=' Watch '+sq_name(target)+': their '+piece_at(after,source)+' on '+sq_name(source)+' can now capture your '+piece_at(after,target)+' there.'
            focus.extend([sq_name(source),sq_name(target)])
            weight=max(weight,60)
            break
    return text,list(dict.fromkeys(focus)),weight

def make_branch(board,entry,label):
    if not entry: return None
    b=board.copy(stack=False)
    actor=b.turn
    baseline=balance(b,actor)
    steps=[]
    for i,stored in enumerate(entry.get('pv',[])[:10]):
        try: m=b.parse_uci(stored['uci'])
        except (KeyError,ValueError): break
        if not m or m not in b.legal_moves or (i==0 and m.uci()!=entry['uci']): break
        after=b.copy(stack=False);after.push(m)
        capture_sq=m.to_square if not b.is_en_passant(m) else chess.square(chess.square_file(m.to_square),chess.square_rank(m.from_square))
        victim=b.piece_at(capture_sq)
        change=balance(after,actor)-baseline
        text,focus,weight=caption(b,m,after,actor)
        steps.append({'ply':i+1,'uci':m.uci(),'san':b.san(m),'side':'you' if b.turn==actor else 'opponent',
                      'text':text,'focus':focus,'weight':weight,'material_change':change,'capture':piece_at(b,capture_sq) if victim else None,
                      'piece':piece_at(b,m.from_square),'from':sq_name(m.from_square),'to':sq_name(m.to_square),
                      'capture_square':sq_name(capture_sq) if victim else None,'check':after.is_check(),'mate':after.is_checkmate()})
        b=after
    # Pick a concrete turning point; bias toward forcing moves, major captures,
    # and earlier events, but include the immediate recapture when present.
    pivot=max(steps,key=lambda s:(s['weight']-1.5*s['ply']+(8 if label=='Your move' and s['side']=='opponent' else 0),-s['ply']),default=None)
    through=max(1,min(len(steps),max(3,pivot['ply']+1))) if pivot else 0
    if through<len(steps) and steps[through]['capture'] and steps[through]['to']==steps[through-1]['to']:
        through+=1
    return {'label':label,'uci':entry['uci'],'san':entry['san'],'expectation':entry['expectation'],'mate':entry.get('mate'),
            'cp':entry.get('cp'),'steps':steps,'through':through,'pivot':pivot['ply'] if pivot else 0}

def line_excerpt(branch):
    return ' '.join(s['san'] for s in branch['steps'][:branch['through']])

def material_description(branch, count):
    steps=branch['steps'][:count]
    if not steps:return ''
    captures=[s for s in steps if s['capture']]
    if not captures:return ''
    # Name both sides' actual captures, including exchanges rather than calling a
    # temporary capture a win. The balance is relative to the starting board.
    def captured(side):
        return [s['capture']+' on '+s['capture_square'] for s in captures if s['side']==side]
    ours,theirs=captured('you'),captured('opponent')
    parts=[]
    if ours: parts.append('you take '+join_names(ours))
    if theirs: parts.append('your opponent takes '+join_names(theirs))
    change=steps[-1]['material_change']
    ending=('your material balance improves by '+str(change) if change>0 else
            'your material balance falls by '+str(-change) if change<0 else 'the net material balance is unchanged')
    if change: ending+=' pawn-value '+('point' if abs(change)==1 else 'points')
    if any(s['capture']=='queen' and s['side']=='you' for s in captures) and any(s['capture']=='queen' and s['side']=='opponent' for s in captures):
        ending+='; both queens have come off the board'
    return 'In '+line_excerpt({**branch,'through':count})+', '+', while '.join(parts)+'; '+ending+'.'

def compact_event(branch,first=False):
    if not branch or not branch['steps']:return ''
    steps=branch['steps']; idx=0 if first else branch['pivot']-1
    event=steps[idx]
    lead=('After '+ ' '.join(s['san'] for s in steps[:idx+1])+', ') if idx else event['san']+': '
    return lead+event['text'][0].lower()+event['text'][1:]

def evaluate_comparison(best,chosen):
    if not chosen or best['uci']==chosen['uci']:return ''
    b,c=best['expectation']*100,chosen['expectation']*100
    if abs(b-c)<.05:return 'The stored engine gives both moves essentially the same expected result, although the lines and precise evaluations may differ.'
    return f'At this search depth, the engine estimates {b:.1f}% expected game result for {best["san"]}, versus {c:.1f}% for {chosen["san"]}.'

def lesson_report(board,best,chosen,verdict):
    same=bool(chosen and chosen['uci']==best['uci'])
    close=verdict in ('Excellent','Great')
    good=make_branch(board,best,'Best move')
    played=make_branch(board,chosen,'Your move') if chosen and not same else None
    if same: opening='Well spotted! '+best['san']+' is Stockfish’s top choice.'
    elif not chosen: opening='Time ran out. Here is the idea behind '+best['san']+'.'
    elif close: opening='Nice find! '+chosen['san']+' is a strong alternative to '+best['san']+'.'
    elif verdict in ('Good','Okay'): opening=chosen['san']+' is a reasonable idea, but compare it with '+best['san']+'.'
    else: opening='Let’s compare your '+chosen['san']+' with '+best['san']+'.'
    best_event=compact_event(good)
    chosen_event=compact_event(played) if played else ''
    if played and len(played['steps'])>1 and played['pivot']>2:
        reply=played['steps'][1]
        chosen_event='After '+played['san']+', '+reply['san']+' — '+reply['text']+' '+chosen_event
    if good['steps'] and good['pivot']>1 and good['steps'][0]['weight']>=20:
        best_event=compact_event(good,first=True)+' '+best_event
    if good['mate'] is not None:
        best_event+=(' Stockfish reports mate in '+str(good['mate'])+' for your side.' if good['mate']>0 else ' Stockfish reports a forced mate against your side.')
    comparison=evaluate_comparison(good,played)
    if close: comparison+=' The difference is small under this scoring model; there is no clear mistake to correct.'
    if played and not close and best.get('mate') is not None and best['mate']>0 and not (chosen.get('mate') is not None and chosen['mate']>0):
        comparison+=' Only the preferred line has a reported forced mate at this depth.'
    summary=' '.join(x for x in [opening,chosen_event,best_event,comparison] if x)
    paragraphs=[opening]
    for branch in ([played,good] if played else [good]):
        steps=branch['steps']
        if not steps:continue
        first=steps[0];pivot=steps[branch['pivot']-1]
        title='Your move' if branch is played else ('Why '+best['san']+' works' if same else 'What to look for instead')
        text=title+': '+first['san']+' — '+first['text']
        # Explain actual replies and later critical events rather than narrating
        # every quiet move; the Show lesson includes the complete prefix.
        if len(steps)>1:
            text+=' Look at '+steps[1]['san']+': '+steps[1]['text']
        if pivot['ply']>2:
            text+=' Now follow '+ ' '.join(s['san'] for s in steps[2:pivot['ply']])+'. '+pivot['text']
        material=material_description(branch,branch['through'])
        if material:text+=' '+material
        if branch is played and any(s['capture']=='queen' and s['side']=='you' for s in steps[:branch['through']]) and any(s['capture']=='queen' and s['side']=='opponent' for s in steps[:branch['through']]):
            text+=' If you were looking to exchange queens, this is the trade the engine line actually reaches.'
        if branch['mate'] is not None:
            text+=(' Stockfish reports mate in '+str(branch['mate'])+' for your side.' if branch['mate']>0 else ' Stockfish reports a forced mate against your side.')
        paragraphs.append(text)
    if played and played['steps'] and good['steps']:
        count=min(played['through'],good['through'])
        a=good['steps'][count-1]['material_change'];b=played['steps'][count-1]['material_change']
        if a>b:
            comparison+=' After '+str(count)+' half-moves, the '+good['san']+' line leaves you '+str(a-b)+' pawn-value '+('point' if a-b==1 else 'points')+' better off in material than '+played['san']+'.'
        elif a<b:
            comparison+=' Notice that after '+str(count)+' half-moves, '+good['san']+' actually has a worse material balance than '+played['san']+'. Material alone does not explain this preference; compare the specific threats and checks above.'
    if comparison:paragraphs.append(comparison)
    # Explicitly mark the line as a prediction; never claim an unverified
    # sequence is forced or infer the player's private intentions.
    paragraphs.append('Use Show to follow the moves. These are engine-predicted replies, not the only possible responses.')
    branches=[x for x in (played,good) if x and x['steps']]
    return summary,'\n\n'.join(paragraphs),branches
