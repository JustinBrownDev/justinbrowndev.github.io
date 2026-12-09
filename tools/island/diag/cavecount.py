import numpy as np, glob, os, sys
tot=0
for fn in sorted(glob.glob(sys.argv[1] + '/volume-cache/*.npz')):
    d=np.load(fn); q=d['q'].astype(np.int16); air=q>0; rock=q<0
    above=np.flip(np.maximum.accumulate(np.flip(rock,2),2),2)
    roofed=air.copy(); roofed[:,:,:-1]&=above[:,:,1:]; roofed[:,:,-1]=False
    n=int(roofed.sum()); tot+=n
    if n:
        kk=np.nonzero(roofed)[2]; print(os.path.basename(fn), n, 'y', (kk.min()+int(d['k0']))*4, (kk.max()+int(d['k0']))*4)
print('total', tot)
