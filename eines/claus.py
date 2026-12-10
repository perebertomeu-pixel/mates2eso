"""Genera claus per a Preu Final: color (0 taronja,1 verd,2 blau,3 lila) i grup (0 A,1 B,2 C,3 D) amagats dins la clau."""
import random
AL='ACDFHJKMNPRTUVWXY3479';KW=[3,7,1,9,5];GW=[5,2,8,3,6]
def info(k):
    ix=[AL.index(c) for c in k]
    if sum(i*w for i,w in zip(ix,KW))%13: return None
    return sum(i*(j+1) for j,i in enumerate(ix))%4, sum(i*w for i,w in zip(ix,GW))%4
def nova(color,grup,usades=set(),rng=random.SystemRandom()):
    while True:
        k=''.join(rng.choice(AL) for _ in range(5))
        if k not in usades and info(k)==(color,grup) and not k.isdigit():
            usades.add(k);return k
if __name__=='__main__':
    for c in range(4):
        print([nova(c,g) for g in range(4)])
