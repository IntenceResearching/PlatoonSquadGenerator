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

-- OnStartBuild's order is known before native callbacks, whereas the
-- Upgrading state and built.IsUpgrade may only be set after those callbacks.
-- Record only identity of the active native upgrade, never issue commands.
do
    local previous=Unit.OnStartBuild
    if previous then
        Unit.OnStartBuild=function(self,built,order)
            self.PSGNativeUpgradeTarget=order=='Upgrade' and built or nil
            return previous(self,built,order)
        end
    end
end
-- v120 audit: the recorded identity must not outlive the build task. Clear
-- it when that task stops or fails so a later observer can never read a
-- stale upgrade target. Guards mirror OnStartBuild: no native method, no hook.
do
    local function clearUpgradeTarget(self,built)
        if rawequal(self.PSGNativeUpgradeTarget,built) then
            self.PSGNativeUpgradeTarget=nil
        end
    end
    local previousStop=Unit.OnStopBuild
    if previousStop then
        Unit.OnStopBuild=function(self,built)
            clearUpgradeTarget(self,built)
            return previousStop(self,built)
        end
    end
    local previousFailed=Unit.OnFailedToBuild
    if previousFailed then
        Unit.OnFailedToBuild=function(self,built)
            clearUpgradeTarget(self,built)
            return previousFailed(self,built)
        end
    end
end
