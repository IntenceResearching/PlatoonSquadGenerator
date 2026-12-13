-- addUnitSelection must be a boolean; the engine attaches the current selection.
function PlatoonProbeStart()
    SimCallback({ Func = "PlatoonProbeStart", Args = {} }, true)
end

function PlatoonProbeSnapshot()
    SimCallback({ Func = "PlatoonProbeSnapshot", Args = {} }, true)
end

function PlatoonProbeStop()
    SimCallback({ Func = "PlatoonProbeStop", Args = {} }, true)
end
