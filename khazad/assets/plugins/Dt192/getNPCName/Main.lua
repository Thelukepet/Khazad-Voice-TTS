import "Turbine.Gameplay"

-- Khazad looks for this mark, so other lines in Script.log are not taken for a name
local mark = "KhazadNPC: "

local player = Turbine.Gameplay.LocalPlayer.GetInstance()

player.TargetChanged = function(sender, args)
    local target = sender:GetTarget()
    -- Also called when the target is lost. There is no name to write then
    if target == nil then
        return
    end
    local targetName = target:GetName() or "Target name not found"

    -- gets logged in documents\The Lord of the Rings Online\script.log
    Turbine.Engine.ScriptLog(mark .. targetName)

    -- Prints to the in game chat if uncommented
    -- Turbine.Shell.WriteLine(targetName)
end
