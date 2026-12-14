"""Integer prefix accounting. No hidden headings, labels or assistance."""
import numpy as np
import hashlib
from screen import BODY, CUTS, NAMES, PAY, profile, require

NC=len(CUTS)
RATES=np.array(PAY,'i8')


class Account:
    def __init__(self,roster):
        self.cases=0
        self.words=0
        self.index=0
        self.bits=0
        self.data=np.zeros((9,NC),'i8')
        self.histogram=np.zeros((4,NC,16),'i8')
        self.free=np.zeros((4,NC),'i8')
        self.lo=np.full((4,NC),2**50,'i8')
        self.high=np.zeros((4,NC),'i8')
        self.total=np.zeros(4,'i8')
        self.extra=np.zeros((2,30),'i8')
        self.local=np.zeros((2,29),'i8')
        self.tail=np.zeros((2,29),'i8')
        self.digest=hashlib.sha256()
        self.menus=roster
        self.num=np.arange(4,33,dtype='i8')
        self.blocks=np.arange(1,1+64*3072//BODY)
        self.arms=np.arange(4,dtype='i4')*NC*16

    def add(self,y,bytes_,bits,debug=False):
        require(0<=8*bytes_-bits<8,'index charge')
        summary,complete,short,schemes,case=profile(y,self.menus,debug)
        frees=summary[5:]//8-bytes_
        self.cases+=1
        self.words+=y.size
        self.data+=summary
        self.total+=complete
        self.free+=frees
        self.lo=np.minimum(self.lo,frees)
        self.high+=summary[5:]%8
        self.index+=bytes_
        self.bits+=bits
        self.extra+=short
        c=np.array([case['mixed'],case['separate']],dtype='i8')[:,None]
        self.local+=c//self.num
        self.tail+=c%self.num
        # Record each block at its highest qualifying cut. Recover cumulative
        # per-cut histograms via suffix sums in the final receipt.
        ranks=summary[4]//BODY
        eligible=np.searchsorted(-ranks,-self.blocks[:ranks[0]],side='right')-1
        best=np.where(RATES[schemes[2]]>RATES[schemes[1]],schemes[2],schemes[1])
        ordered=np.vstack((schemes,best))
        slots=ordered+eligible[None,:]*16+self.arms[:,None]
        self.histogram+=np.bincount(slots.ravel(),minlength=self.histogram.size).reshape(self.histogram.shape)
        for x in (summary,short,schemes):self.digest.update(np.ascontiguousarray(x,dtype='<i4'))
        self.digest.update(np.array([bytes_,bits],'<i4'))
        return frees

    def final(self):
        hist=np.cumsum(self.histogram[:,::-1,:],axis=1)[:,::-1,:]
        rates=hist@RATES
        total=hist.sum(2)
        require(np.all(total==total[0]),'group counts')
        require(np.all(self.data[5:]==rates+self.data[3]-BODY*total),'price reconstruction')
        require(np.all(8*(self.free+self.index)+self.high==self.data[5:]),'rounding')
        return dict(strips=self.cases,positions=self.words,index=self.index,bits=self.bits,
                    intervals=self.total.tolist(),sums=self.data.tolist(),hist=hist.tolist(),
                    net=self.free.tolist(),worst=self.lo.tolist(),padding=self.high.tolist(),
                    successes=self.extra.tolist(),local=self.local.tolist(),tails=self.tail.tolist(),
                    sha=self.digest.hexdigest())
