"""Development helper: compare estimator settings on the Monte Carlo draws (not part of the check)."""
import sys, collections
from concurrent.futures import ProcessPoolExecutor
import lift.evaluate as E
from lift.estimators import Settings
from lift.evaluate import _metrics, _rmse_ratio
V = {
 'base': dict(tune=False),
 'tune_k30': dict(tune=True, max_donors=30),
 'tune_k30_raw': dict(tune=True, max_donors=30, studentize=False),
 'tune_k30_r3': dict(tune=True, max_donors=30, ridge=3.0),
 'tune_k30_r03': dict(tune=True, max_donors=30, ridge=0.3),
}
def init(v): E.SETTINGS = Settings(**V[v])
if __name__ == '__main__':
    n = int(sys.argv[1]); M = int(sys.argv[2]); panels = sys.argv[3].split(','); names = sys.argv[4:]
    for v in names:
        with ProcessPoolExecutor(9, initializer=init, initargs=(v,)) as ex:
            for pn in panels:
                d = list(ex.map(E.run_draw, [(pn,i,11,M) for i in range(n)], chunksize=4))
                m = _metrics(d); a=m['ascm']
                z = collections.Counter(x['zeta'] for x in d)
                print(v, pn, 'rmse', {k: round(100*m[k]['pooled_rmse'],2) for k in m}, 'ratio_did %.2f'%_rmse_ratio(d,'ascm','did')[0],
                      'fp %.3f cov %.3f'%(a['0.0']['reject'], a['0.05']['coverage']), 'did fp %.3f cov %.3f'%(m['did']['0.0']['reject'], m['did']['0.05']['coverage']), 'zeta', dict(z), flush=True)
