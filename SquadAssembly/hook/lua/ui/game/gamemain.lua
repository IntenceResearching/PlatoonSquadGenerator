-- Small functional entry point for the passive preview. No hotkeys or stock
-- selection/control-group bindings are registered or modified.
do
    local previous = CreateUI
    local button = false
    function CreateUI(isReplay)
        previous(isReplay)
        if isReplay or button then return end
        local ok = pcall(function()
            local UIUtil = import('/lua/ui/uiutil.lua')
            local Layout = import('/lua/maui/layouthelpers.lua')
            local frame = GetFrame(0)
            button = UIUtil.CreateButtonWithDropshadow(frame, '/BUTTON/medium/', 'Отряд')
            Layout.AtLeftTopIn(button, frame, 16, 180)
            button.OnClick = function()
                SimCallback({ Func='SquadAssemblyPreview', Args={} }, true)
            end
        end)
        if not ok then
            button = false
            WARN('[SQUAD_PREVIEW] button_create_failed')
        end
    end
end
