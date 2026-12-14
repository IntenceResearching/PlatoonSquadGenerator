-- Observe native transitions only. Never change repeat/pause/queue/Guard.
-- Nil means no transition has been observed, not an assumed default false.
do
    local startRepeat=Unit.OnStartRepeatQueue
    local stopRepeat=Unit.OnStopRepeatQueue
    Unit.OnStartRepeatQueue=function(self)
        self.PSGNativeRepeat=true
        if startRepeat then return startRepeat(self) end
    end
    Unit.OnStopRepeatQueue=function(self)
        self.PSGNativeRepeat=false
        if stopRepeat then return stopRepeat(self) end
    end
end
