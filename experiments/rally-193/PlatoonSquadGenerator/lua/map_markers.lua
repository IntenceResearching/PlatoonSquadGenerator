-- v131. Everything the mod draws on the map: rally points, the squad's places, the pick-up
-- circle and the route. Projection of what the sim already published: no sim units, no
-- orders, no pings.
--
-- * Icons are the game's own command models (WorldMesh), as in FAF's rallypoint.lua.
-- * Circles and lines are FAF world-view shapes. They are drawn without a depth test
--   (FA-Binary-Patches section/DrawFunc.cpp, "TAlphaBlendLinearSampleNoDepth") and never
--   thinner than two pixels.
-- * One driver, 30 times a second. Shapes are pooled: a frame changes their fields and
--   creates none, unless the picture itself has grown.
-- * Without shapes or models (another client, a broken file) the letters of v130 remain.
local Module={}
local ORDER={'selected','always','never'}
local PREFERENCE='platoon_squad_generator_map_mode'
local ICON_SCALE=0.10
-- Bounds for points, rings and route steps. Strategic zoom reduces detail,
-- but route geometry and the panel's group remain available.
local MAX_POINTS=48
local MAX_RINGS=16
local MAX_STEPS=24
local MAX_MARKS=14
local MAX_ALLY_GROUPS=4
local MAX_ALLY_STEPS=16
local MAX_ALLY_MARKS=6
local MAX_FILLS=12
local FAR_ZOOM=0.4 -- detail threshold only: route geometry is never hidden by zoom
local RGB={zone='ff4a1e',rally='40dfff',other='9ab4c4',patrol='70ff70',move='ffd050',free='d6e4ea',coming='5de2ff',taken='8df0aa',found='8df0aa',trajectory='c69bff',
    -- v176: the trajectory joined to the selected one is yellow with a glow,
    -- so the pair reads as a pair where the player picks (owner, 2026-12-29).
    linked='ffe066'}
local SHARE_PREFERENCE='platoon_squad_generator_share_routes'
local ALLY_PREFERENCE='platoon_squad_generator_show_ally_routes'
local shades={}
-- Colours of one tint at 16 opacities, made once: an animation must not build strings.
local function Shade(rgb,level)
    local row=shades[rgb]
    if not row then row={}; shades[rgb]=row end
    local i=math.max(0,math.min(15,math.floor(level+0.5)))
    if not row[i] then row[i]=string.format('%02x',i*17)..rgb end
    return row[i]
end
local function Tint(color)
    if type(color)~='string' then return 'ffffff' end
    local rgb=string.lower(string.sub(color,-6))
    if string.len(rgb)~=6 or string.find(rgb,'[^0-9a-f]') then return 'ffffff' end
    return rgb
end
-- WorldView can be destroyed while a layer still owns it. FAF exposes the
-- C-side liveness check as global IsDestroyed(view), not view:IsDestroyed().
-- Keep the check protected: older clients and mocks may not provide it.
local function ViewAlive(view)
    if not view then return false end
    local ok,destroyed=pcall(function()
        if type(IsDestroyed)=='function' then return IsDestroyed(view) end
        return false
    end)
    return ok and not destroyed
end
local function Usable(view)
    if not ViewAlive(view) then return false end
    local ok,usable=pcall(function()
        return view.Project and view.Width and view.Height and view.Left and view.Top and view.Depth
            and view._cameraName~='MiniMap'
    end)
    return ok and usable==true
end
local function ViewDepth(view)
    if not ViewAlive(view) then return nil end
    local ok,depth=pcall(function() return view.Depth() end)
    if not ok or type(depth)~='number' then return nil end
    return depth
end
local function ViewHidden(view)
    if not ViewAlive(view) then return true end
    local ok,hidden=pcall(function() return view.IsHidden and view:IsHidden() or false end)
    -- A live view keeps the existing SafeFrame retry on an engine error.
    if not ok then error(hidden) end
    return hidden==true
end
local function ViewProjection(view,position)
    -- Check before IsHidden and Project, then protect the whole coordinate read.
    -- false means a dead view; nil means hidden or no projected point.
    if not ViewAlive(view) then return false end
    local ok,result=pcall(function()
        if view.IsHidden and view:IsHidden() then return nil end
        local at=view:Project(position)
        if not at then return nil end
        local width,height,left,top=view.Width(),view.Height(),view.Left(),view.Top()
        if type(at.x)~='number' or type(at.y)~='number' or type(width)~='number'
            or type(height)~='number' or type(left)~='number' or type(top)~='number' then return nil end
        return {x=at.x,y=at.y,width=width,height=height,left=left,top=top}
    end)
    -- A live view's projection failure must keep the existing retry path.
    -- Only a liveness failure returns false and hides the projection at once.
    if not ok then error(result) end
    return result
end
local function HasShapes(view)
    if not ViewAlive(view) then return false end
    local ok,shapes=pcall(function() return view.AddShape~=nil end)
    return ok and shapes==true
end
local function IsPoint(p)
    return type(p)=='table' and type(p[1])=='number' and type(p[2])=='number' and type(p[3])=='number'
end

-- Mode of the map. It lives in the player's profile and never reaches the sim.
function Module.IsMode(mode)
    for _,name in ipairs(ORDER) do if name==mode then return true end end
    return false
end
function Module.ReadMode()
    local ok,stored=pcall(function() return GetPreference(PREFERENCE) end)
    return ok and Module.IsMode(stored) and stored or ORDER[1]
end
function Module.NextMode(mode)
    for i,name in ipairs(ORDER) do if name==mode then return ORDER[i+1] or ORDER[1] end end
    return ORDER[1]
end
function Module.SaveMode(mode)
    local ok,err=pcall(function() SetPreference(PREFERENCE,mode) end)
    if not ok then WARN('[PSG_PLAYTEST_UI] map_mode_not_saved: '..tostring(err)) end
end
-- The owner-facing route control has its own four-state vocabulary.  Keep the
-- old three-state preference/API intact for old profiles and for the preserved
-- v172 mock scenarios; the new control migrates the old value when it first
-- reads a profile without an explicit route-visibility preference.
local ROUTE_ORDER={'route_selected','route_all','route_own','route_never'}
local ROUTE_PREFERENCE='platoon_squad_generator_route_visibility'
function Module.IsRouteMode(mode)
    for _,name in ipairs(ROUTE_ORDER) do if name==mode then return true end end
    return false
end
function Module.ReadRouteMode()
    local ok,stored=pcall(function() return GetPreference(ROUTE_PREFERENCE) end)
    if ok and Module.IsRouteMode(stored) then return stored end
    local legacy=Module.ReadMode()
    if legacy=='always' then return 'route_all' end
    if legacy=='never' then return 'route_never' end
    return 'route_selected'
end
function Module.NextRouteMode(mode)
    for i,name in ipairs(ROUTE_ORDER) do
        if name==mode then return ROUTE_ORDER[i+1] or ROUTE_ORDER[1] end
    end
    return ROUTE_ORDER[1]
end
function Module.SaveRouteMode(mode)
    if not Module.IsRouteMode(mode) then return end
    local ok,err=pcall(function() SetPreference(ROUTE_PREFERENCE,mode) end)
    if not ok then WARN('[PSG_PLAYTEST_UI] route_mode_not_saved: '..tostring(err)) end
end
-- Route sharing and route viewing are separate consent decisions. Both default
-- to false; an old payload without mapVisibility therefore cannot reveal a route.
local function ReadBool(key)
    local ok,value=pcall(function() return GetPreference(key) end)
    return ok and value==true
end
local function SaveBool(key,value)
    local ok,err=pcall(function() SetPreference(key,value==true) end)
    if not ok then WARN('[PSG_PLAYTEST_UI] map_preference_not_saved key='..tostring(key)..' '..tostring(err)) end
end
function Module.ReadShareRoutes() return ReadBool(SHARE_PREFERENCE) end
function Module.ReadAllyRoutes() return ReadBool(ALLY_PREFERENCE) end
function Module.SaveShareRoutes(value) SaveBool(SHARE_PREFERENCE,value) end
function Module.SaveAllyRoutes(value) SaveBool(ALLY_PREFERENCE,value) end

-- One stretch of the route with marks running along it.
local function Track(points,closed,maxMarks)
    local track={segments={},total=0,count=0,spacing=0}
    local n=table.getn(points)
    for i=1,(closed and n or n-1) do
        local a,b=points[i],points[i+1] or points[1]
        local dx,dy,dz=b[1]-a[1],b[2]-a[2],b[3]-a[3]
        local length=math.sqrt(dx*dx+dz*dz)
        if length>1 then
            table.insert(track.segments,{a=a,b=b,from=track.total,length=length,dx=dx/length,dy=dy/length,dz=dz/length})
            track.total=track.total+length
        end
    end
    if track.total<=1 then return nil end
    track.spacing=math.max(18,track.total/(maxMarks or MAX_MARKS))
    track.count=math.max(1,math.floor(track.total/track.spacing))
    track.spacing=track.total/track.count
    return track
end
-- Ally routes are lines only: no unit names, places, or new waypoint icons.
-- The publisher has already opted in; this function only bounds the picture.
local function AllyRouteTracks(ally)
    local approach,loop={},{}
    local rally=ally.rally or ally.position
    if IsPoint(rally) then table.insert(approach,rally) end
    local route=type(ally.route)=='table' and ally.route or {}
    for i,step in ipairs(route) do
        if i>MAX_ALLY_STEPS then break end
        if type(step)=='table' and IsPoint(step.position) then
            local patrol=step.action=='patrol'
            if table.getn(loop)==0 then table.insert(approach,step.position) end
            if patrol or table.getn(loop)>0 then table.insert(loop,step.position) end
        end
    end
    local out={}
    local approachTrack=Track(approach,false,MAX_ALLY_MARKS)
    if approachTrack then table.insert(out,approachTrack) end
    if table.getn(loop)>1 then
        local loopTrack=Track(loop,true,MAX_ALLY_MARKS)
        if loopTrack then table.insert(out,loopTrack) end
    end
    return out
end
-- What must be on the map now. nil: nothing. `main` is the group whose route and places are
-- drawn: that of the selected factory, or the group open in the panel in the mode "always".
function Module.Scene(input)
    local mode,main,snapshot=input.mode,input.main,input.snapshot or {}
    local unified=input.routeVisibility==true or mode=='route_own'
        or mode=='route_all' or mode=='route_never'
    -- The selected route state deliberately shares the old selected scene:
    -- this keeps existing profiles and the preserved map mocks stable.
    if mode=='route_selected' then mode='selected'; unified=false end
    if mode=='never' or type(input.army)~='number' or input.army<1 then return nil end
    -- The army-level zone is useful even with no factory selected.  Do not let
    -- the selected-factory early return hide the rectangle being drawn.
    local hasZone=type(input.zone)=='table'
        and (input.zone.placed==true or input.zone.preview==true)
    if mode=='route_never' and not hasZone then return nil end
    if mode=='selected' and main==nil and not input.selected and not hasZone then return nil end
    local scene={key=tostring(input.army)..'/'..tostring(mode)..'/'..tostring(main),mode=mode,points={},rings={},tracks={},hidden=0,allyTracks=0}
    local function point(p)
        if not IsPoint(p.position) then return end
        if table.getn(scene.points)>=MAX_POINTS then scene.hidden=scene.hidden+1; return end
        local native=input.native
        p.native=p.own and IsPoint(native) and math.abs(native[1]-p.position[1])<1 and math.abs(native[3]-p.position[3])<1 or false
        table.insert(scene.points,p)
    end
    local detailed=main~=nil and snapshot.id==main and snapshot.state~='off' and snapshot.state~='none'
    local mainRow
    for _,g in ipairs(input.groups or {}) do if main~=nil and g.id==main then mainRow=g end end
    local function group(g)
        local own=g.id==main
        point({kind='rally',position=g.rally,text='#'..tostring(g.id),rgb=own and RGB.rally or RGB.other,own=own})
        if IsPoint(g.rally) then
            table.insert(scene.rings,{id=g.id,own=own,position=g.rally,radius=g.circle,search=g.search,rgb=own and RGB.rally or RGB.other})
        end
    end
    -- Draw one factory route from either the selected snapshot or a group row.
    -- The row route is present only when the sim was asked to include it; no
    -- route is invented here from a rally point.
    local function drawRoute(g,own)
        if type(g)~='table' or type(g.route)~='table' then return end
        local approach,loop={},{}
        if IsPoint(g.rally) then table.insert(approach,g.rally) end
        for i,step in ipairs(g.route) do
            if type(step)=='table' and IsPoint(step.position) then
                if i<=MAX_STEPS then
                    local patrol=step.action=='patrol'
                    point({kind=patrol and 'patrol' or 'move',position=step.position,text=tostring(i),
                        rgb=patrol and RGB.patrol or RGB.move,own=own})
                    if table.getn(loop)==0 then table.insert(approach,step.position) end
                    if patrol or table.getn(loop)>0 then table.insert(loop,step.position) end
                else scene.hidden=scene.hidden+1 end
            end
        end
        for _,made in ipairs({{Track(approach,false),RGB.move},{table.getn(loop)>1 and Track(loop,true) or nil,RGB.patrol}}) do
            if made[1] then made[1].rgb=made[2]; table.insert(scene.tracks,made[1]) end
        end
    end
    if mode~='route_never' then
        if mainRow and mainRow.rally then group(mainRow)
        elseif detailed and snapshot.rally then group({id=main,rally=snapshot.rally}) end
    end
    if detailed and mode~='route_never' then
        drawRoute({rally=snapshot.rally,route=snapshot.route},true)
        scene.places=snapshot.places
    end
    if unified and (mode=='route_own' or mode=='route_all') then
        for _,g in ipairs(input.groups or {}) do
            if g.id~=main then drawRoute(g,false) end
        end
    end
    -- v153: the zone the experimentals are identified in.  Route visibility
    -- never hides an actively drawn zone; this is the selected-mode exception
    -- preserved from v172, now also explicit for the new "never" route state.
    if type(input.zone)=='table' and (input.zone.placed==true or input.zone.preview==true) then
        local radius=tonumber(input.zone.radius) or 0
        local x,z=tonumber(input.zone.x),tonumber(input.zone.z)
        local shape=input.zone.shape=='square' and 'square'
            or input.zone.shape=='rectangle' and 'rectangle' or 'circle'
        if radius>0 and x~=nil and z~=nil then
            scene.zone={shape=shape,x=x,z=z,radius=radius,rgb=RGB.zone,
                preview=input.zone.preview==true,
                minX=tonumber(input.zone.minX),maxX=tonumber(input.zone.maxX),
                minZ=tonumber(input.zone.minZ),maxZ=tonumber(input.zone.maxZ)}
            point({kind='zone',position={x,0,z},text='',rgb=RGB.zone,own=true})
        end
    end
    -- `style`: nil for a plain trajectory; 'edited' for the one open in the
    -- panel (v176: the point held by the mouse button gets a breathing ring,
    -- like the game's own waypoint under the cursor); 'linked' for the partner
    -- of the edited one (yellow, glowing).
    local function drawTrajectory(t,style)
        if type(t)~='table' then return end
        local rgb=style=='linked' and RGB.linked or RGB.trajectory
        local list={}
        for i,p in ipairs(t.points or {}) do
            if IsPoint(p) then
                table.insert(list,p)
                point({kind='trajectory',position=p,text=tostring(i),rgb=rgb,own=true})
                if style=='edited' and input.dragIndex==i then
                    table.insert(scene.rings,{handle=true,own=true,position=p,rgb=rgb})
                end
            else scene.hidden=scene.hidden+1 end
        end
        local loop=Track(list,true)
        if loop then
            loop.rgb=rgb; loop.glow=style=='linked'
            table.insert(scene.tracks,loop)
        end
    end
    if mode~='route_never' then
        -- v145: the trajectory the player is editing.  In the two all-own
        -- modes the snapshot list is also available, so every own trajectory
        -- follows the same visibility choice rather than only the open row.
        local edited,linked=input.trajectory,input.linked
        if edited then drawTrajectory(edited,'edited') end
        if type(linked)=='table' and (not edited or linked.id~=edited.id) then
            drawTrajectory(linked,'linked')
        end
        if unified and type(input.trajectories)=='table' then
            for _,t in ipairs(input.trajectories) do
                if (not edited or t.id~=edited.id) and (type(linked)~='table' or t.id~=linked.id) then
                    drawTrajectory(t)
                end
            end
        end
    end
    if mode=='always' or mode=='route_all' or mode=='route_own' then
        for _,g in ipairs(input.groups or {}) do if g.id~=main then group(g) end end
    end
    -- Ally rally markers are not patrol routes.  The new own/never states hide
    -- ally routes completely; the all state still requires the publisher's
    -- explicit mapVisibility consent in AllyRallies().
    if mode~='route_own' and mode~='route_never' then
        for _,ally in ipairs(input.allies or {}) do
            point({kind='rally',position=ally.position,text='',rgb=Tint(ally.color)})
            if IsPoint(ally.position) then table.insert(scene.rings,{ally=true,position=ally.position,rgb=Tint(ally.color)}) end
        end
        local allyGroups=0
        for _,ally in ipairs(input.allyRoutes or {}) do
            if allyGroups>=MAX_ALLY_GROUPS then scene.hidden=scene.hidden+1; break end
            local tracks=AllyRouteTracks(ally)
            if table.getn(tracks)>0 then
                allyGroups=allyGroups+1
                for _,track in ipairs(tracks) do
                    track.rgb=Tint(ally.color); track.ally=true
                    table.insert(scene.tracks,track)
                end
            end
        end
        scene.allyTracks=allyGroups
    end
    if table.getn(scene.rings)>MAX_RINGS then
        local kept={}
        for _,ring in ipairs(scene.rings) do if ring.own then table.insert(kept,ring) end end
        scene.hidden=scene.hidden+table.getn(scene.rings)-table.getn(kept); scene.rings=kept
    end
    return scene
end

local function Load(path,name)
    local value
    local ok,err=pcall(function() value=import(path)[name] end)
    if not ok or not value then
        WARN('[PSG_PLAYTEST_UI] map_part_missing name='..name..' '..tostring(err)); return false
    end
    return value
end
function Module.New(UI,L,language,Perf)
    local self={scene=false,key=false,army=false,layers={},meshes={},driver=false,lib=false,clock=0,warnings=0,
        retry=0,rings={},places={},fills=0,logged=false,logs=0,
        -- v192: what this layer has created and destroyed since the panel was
        -- made (audit of game 28353737: repeated `focus` and a growing client
        -- heap).  Read by the ui_summary line; never a decision.
        ledger={created={},destroyed={},clears=0,updates=0}}
    local function Made(kind,amount) local c=self.ledger.created; c[kind]=(c[kind] or 0)+(amount or 1) end
    local function Gone(kind,amount) local d=self.ledger.destroyed; d[kind]=(d[kind] or 0)+(amount or 1) end
    function self:Ledger() return self.ledger end
    local function Library()
        if self.lib then return self.lib end
        local lib={Circle=Load('/lua/ui/game/shapes/circleshape.lua','CircleShape'),
            Line=Load('/lua/ui/game/shapes/lineshape.lua','LineShape'),
            Mesh=Load('/lua/ui/controls/worldmesh.lua','WorldMesh'),icons=false}
        local rally=Load('/lua/ui/game/commandmeshes.lua','rallyMeshes')
        local command=Load('/lua/ui/game/commandmeshes.lua','commandMeshResources')
        if lib.Mesh and rally and command then lib.icons={rally=rally.Move,patrol=command.Patrol,move=command.Move,trajectory=rally.Move} end
        self.lib=lib
        return lib
    end
    local function Warn(text)
        if self.warnings<3 then self.warnings=self.warnings+1; WARN('[PSG_PLAYTEST_UI] '..text) end
    end
    local function DropLayer(layer)
        Gone('labels',table.getn(layer.labels)); Gone('circles',table.getn(layer.circles)); Gone('lines',table.getn(layer.lines))
        for _,list in ipairs({layer.labels,layer.circles,layer.lines}) do
            for _,object in ipairs(list) do pcall(object.Destroy,object) end
        end
        layer.labels={}; layer.circles={}; layer.lines={}
    end
    function self:Clear()
        self.ledger.clears=self.ledger.clears+1
        if self.driver then pcall(self.driver.Destroy,self.driver); self.driver=false; Gone('frame_drivers') end
        for _,layer in pairs(self.layers) do DropLayer(layer) end
        for _,m in ipairs(self.meshes) do if m.mesh then pcall(m.mesh.Destroy,m.mesh); Gone('meshes') end end
        self.layers={}; self.meshes={}; self.rings={}; self.places={}; self.fills=0
        self.scene=false; self.key=false
    end

    -- The model of a point. Every point keeps `icon`: whether something is drawn there.
    local function PlaceIcons(points)
        local lib=Library()
        for i=1,math.max(table.getn(points),table.getn(self.meshes)) do
            local p,m=points[i],self.meshes[i]
            -- Keep a pooled mesh even for a native-looking point. Near the
            -- camera Frame hides it to avoid doubling FAF's icon; at strategic
            -- zoom it becomes the fallback instead of disappearing with LOD.
            local files=p and lib.icons and lib.icons[p.kind]
            if files then
                local ok,err=pcall(function()
                    if not m then m={}; self.meshes[i]=m end
                    if not m.mesh then m.mesh=lib.Mesh(); Made('meshes') end
                    if m.kind~=p.kind then
                        m.mesh:SetMesh({MeshName=files[1],TextureName=files[2],ShaderName='RallyPoint',UniformScale=ICON_SCALE,LODCutoff=0})
                        m.mesh:SetLifetimeParameter(10); m.kind=p.kind
                    end
                    m.mesh:SetStance(Vector(p.position[1],p.position[2],p.position[3]))
                    -- Update may run while SafeFrame is in its retry window.
                    -- Never unhide a pooled mesh in that window; Frame will
                    -- apply the normal near/far visibility after recovery.
                    m.mesh:SetHidden(self.retry>0 or self.foreign==true)
                end)
                if not ok then
                    if m and m.mesh then pcall(m.mesh.SetHidden,m.mesh,true) end
                    lib.icons=false; Warn('map_icons_disabled: '..tostring(err))
                end
                p.icon=ok
            else
                if not m then self.meshes[i]={mesh=false} elseif m.mesh then pcall(m.mesh.SetHidden,m.mesh,true) end
                if p then p.icon=p.native end
            end
        end
    end
    local function UpdateMeshVisibility(scene,hideAll,nativeFallback)
        for i,m in ipairs(self.meshes) do
            local p=scene.points[i]
            -- Near the camera the game already draws a native-looking point.
            -- At strategic zoom our pooled mesh is the fallback; if no usable
            -- world view exists, no mesh may remain visible.
            local visible=not hideAll and p and (not p.native or nativeFallback==true)
            if m.mesh then m.mesh:SetHidden(not visible) end
        end
    end
    local function HideMeshes()
        for _,m in ipairs(self.meshes) do
            if m.mesh then pcall(m.mesh.SetHidden,m.mesh,true) end
        end
    end
    -- Animated state survives an update: the circle goes on from where it is, and a place
    -- flashes only when a unit has just taken it.
    local function KeepState(scene)
        local rings={}
        for _,ring in ipairs(scene.rings) do
            local old=ring.id~=nil and self.rings[ring.id]
            ring.shown=ring.radius and (old and old.shown or ring.radius)
            if ring.id~=nil then rings[ring.id]=ring end
        end
        self.rings=rings
        local places,flat={},scene.places or {}
        for i=1,math.floor(table.getn(flat)/5) do
            local base=(i-1)*5
            local place={flat[base+1],flat[base+2],flat[base+3],size=flat[base+4]*0.42,state=flat[base+5]}
            local old=self.places[i]
            if old and old[1]==place[1] and old[3]==place[3] then
                place.fill=old.fill
                if place.state==2 and old.state~=2 then place.fill=0 end
                if place.state~=2 then place.fill=nil end
            end
            places[i]=place
        end
        self.places=places
    end

    local function Circle(layer,x,y,z,radius,color,thickness)
        local lib=self.lib
        if not lib.Circle or not layer.shapes then return end
        layer.usedCircles=layer.usedCircles+1
        local shape=layer.circles[layer.usedCircles]
        if not shape then
            shape=lib.Circle(layer.view,x,y,z,radius,color,thickness); layer.circles[layer.usedCircles]=shape
            Made('circles')
        end
        local p=shape.Position
        p[1]=x; p[2]=y; p[3]=z
        shape.Size=radius; shape.Color=color; shape.Thickness=thickness; shape.Hidden=false
    end
    local function Line(layer,x1,y1,z1,x2,y2,z2,color,thickness)
        local lib=self.lib
        if not lib.Line or not layer.shapes then return end
        layer.usedLines=layer.usedLines+1
        local shape=layer.lines[layer.usedLines]
        if not shape then
            -- Six arguments: FAF's CreateLineShape helper skips `size` and shifts the colour.
            shape=lib.Line(layer.view,{x1,y1,z1},{x2,y2,z2},1,color,thickness); layer.lines[layer.usedLines]=shape
            Made('lines')
        end
        local a,b=shape.Position1,shape.Position2
        a[1]=x1; a[2]=y1; a[3]=z1; b[1]=x2; b[2]=y2; b[3]=z2
        shape.Color=color; shape.Thickness=thickness; shape.Hidden=false
    end
    local function DrawRings(layer,scene,mark)
        for _,ring in ipairs(scene.rings) do
            local p=ring.position
            if ring.handle then
                -- v176: the trajectory point the player is holding breathes.
                local pulse=0.5+0.5*math.sin(self.clock*6)
                Circle(layer,p[1],p[2],p[3],mark*(1.3+0.3*pulse),Shade(ring.rgb,15),0.3)
            elseif ring.ally then Circle(layer,p[1],p[2],p[3],mark*1.6,Shade(ring.rgb,14),0.3)
            elseif ring.shown then
                local searching=ring.search=='searching'
                -- A calm pulse while the search is on, a still ring otherwise.
                local wave=searching and 0.5+0.5*math.sin(self.clock*3.9) or 0
                local rgb=ring.search=='found' and RGB.found or ring.rgb
                Circle(layer,p[1],p[2],p[3],ring.shown,Shade(rgb,searching and 7+7*wave or ring.own and 7 or 5),0.12+0.2*wave)
            else Circle(layer,p[1],p[2],p[3],mark*1.6,Shade(ring.rgb,9),0.2) end
        end
    end
    -- v153: the zone. A circle is two pooled rings (a thick outer one and a thin
    -- breathing inner one); a square is its four edges. Both are drawn at any zoom:
    -- the zone is where the player looks while drawing it.
    local function DrawZone(layer,scene)
        local zone=scene.zone
        if not zone then return end
        local pulse=0.5+0.5*math.sin(self.clock*5.2)
        if zone.shape=='square' or zone.shape=='rectangle' then
            local r,x,z=zone.radius,zone.x,zone.z
            local corners
            if zone.shape=='rectangle' and zone.minX and zone.maxX and zone.minZ and zone.maxZ then
                corners={{zone.minX,zone.minZ},{zone.maxX,zone.minZ},
                    {zone.maxX,zone.maxZ},{zone.minX,zone.maxZ}}
            else
                corners={{x-r,z-r},{x+r,z-r},{x+r,z+r},{x-r,z+r}}
            end
            for i=1,4 do
                local a,b=corners[i],corners[i+1] or corners[1]
                Line(layer,a[1],0,a[2],b[1],0,b[2],Shade(zone.rgb,9+6*pulse),0.45+0.5*pulse)
            end
        else
            Circle(layer,zone.x,0,zone.z,zone.radius,Shade(zone.rgb,9+6*pulse),0.45+0.5*pulse)
            Circle(layer,zone.x,0,zone.z,zone.radius*(0.55+0.25*pulse),Shade(zone.rgb,4+5*pulse),0.25)
        end
    end
    local function DrawPlaces(layer)
        local fills=0
        for _,place in ipairs(self.places) do
            local rgb=place.state==2 and RGB.taken or place.state==1 and RGB.coming or RGB.free
            Circle(layer,place[1],place[2],place[3],place.size,Shade(rgb,place.state==2 and 4 or place.state==1 and 10 or 7),0.08)
            if place.fill and fills<MAX_FILLS then
                fills=fills+1
                -- A ring as thick as its radius is a disc: it grows, then fades out.
                local grown=math.min(1,place.fill/0.45)
                local r=math.max(0.1,place.size*grown/2)
                Circle(layer,place[1],place[2],place[3],r,Shade(RGB.taken,place.fill<0.45 and 9 or 9*(1.2-place.fill)/0.75),r)
            end
        end
    end
    local function DrawTracks(layer,scene,mark,far)
        for _,track in ipairs(scene.tracks) do
            -- v176: a joined trajectory glows -- a wide, faint, breathing line
            -- under the usual one -- so the pair is told apart at a glance.
            local glow=track.glow and 0.5+0.5*math.sin(self.clock*4.5) or nil
            for _,s in ipairs(track.segments) do
                if glow then
                    Line(layer,s.a[1],s.a[2],s.a[3],s.b[1],s.b[2],s.b[3],Shade(track.rgb,3+2*glow),far and 0.9 or 0.6)
                end
                Line(layer,s.a[1],s.a[2],s.a[3],s.b[1],s.b[2],s.b[3],Shade(track.rgb,glow and 9 or 6),far and 0.18 or 0.12)
            end
            local color=Shade(track.rgb,glow and 15 or 13)
            local shift=self.clock*8/track.spacing
            shift=(shift-math.floor(shift))*track.spacing
            local n,s=1,track.segments[1]
            -- At strategic zoom keep the path and fewer, larger chevrons.
            -- This is LOD by density, never a hard disappearance threshold.
            local stride=far and 2 or 1
            for i=1,track.count,stride do
                local at=shift+(i-1)*track.spacing
                while at>s.from+s.length and track.segments[n+1] do n=n+1; s=track.segments[n] end
                local along=math.min(s.length,at-s.from)
                local x,y,z=s.a[1]+s.dx*along,s.a[2]+s.dy*along,s.a[3]+s.dz*along
                local bx,bz=x-s.dx*mark,z-s.dz*mark
                local wx,wz=-s.dz*mark*0.7,s.dx*mark*0.7
                Line(layer,bx+wx,y,bz+wz,x,y,z,color,far and 0.35 or 0.25); Line(layer,bx-wx,y,bz-wz,x,y,z,color,far and 0.35 or 0.25)
            end
        end
    end
    local function DrawLabels(layer,scene)
        local view=layer.view
        for i,p in ipairs(scene.points) do
            local text=p.icon and p.text or '['..L.Text('marker_'..p.kind,nil,language)..p.text..']'
            local label=layer.labels[i]
            if not label then
                local depth=ViewDepth(view)
                if depth==nil then return false end
                label=UI.CreateText(GetFrame(0),text,12,UI.bodyFont,true)
                label:DisableHitTest(); label.Depth:Set(depth+5)
                -- Render after the world/glow pass, like FAF's native ping overlay.
                label:SetRenderPass(UI.UIRP_PostGlow)
                label.psgText=text; layer.labels[i]=label
                Made('labels')
            end
            if label.psgText~=text then label.psgText=text; label:SetText(text) end
            if label.psgTint~=p.rgb then label.psgTint=p.rgb; label:SetColor(Shade(p.rgb,15)) end
            local at=nil
            if text~='' then
                at=ViewProjection(view,Vector(p.position[1],p.position[2],p.position[3]))
                if at==false then return false end
            end
            if not at or at.x<0 or at.y<0 or at.x>at.width or at.y>at.height then label:Hide()
            else
                label.Left:Set(at.left+at.x+(p.icon and 9 or -label.Width()/2))
                label.Top:Set(at.top+at.y-label.Height()-(p.icon and 2 or 4)); label:Show()
            end
        end
        for i=table.getn(scene.points)+1,table.getn(layer.labels) do layer.labels[i]:Hide() end
        return true
    end
    local function HideFrom(list,first) for i=first,table.getn(list) do list[i].Hidden=true end end
    local function HideLayer(layer)
        -- Each object gets its own protected hide. If one Maui control is
        -- already destroyed, the remaining labels and shapes must still be
        -- hidden instead of leaving a partially visible map during retry.
        for _,label in ipairs(layer.labels or {}) do pcall(label.Hide,label) end
        for _,shape in ipairs(layer.circles or {}) do pcall(function() shape.Hidden=true end) end
        for _,shape in ipairs(layer.lines or {}) do pcall(function() shape.Hidden=true end) end
    end
    local function Zoom(view)
        local far,zoom=false,100
        pcall(function()
            local camera=GetCamera(view._cameraName)
            -- GetZoom is the actual camera distance on current FAF. The target
            -- value is a compatibility fallback for older clients and mocks.
            local ok,value=pcall(function() return camera:GetZoom() end)
            zoom=ok and type(value)=='number' and value or camera:GetTargetZoom()
            local minimum=camera:GetMinZoom()
            far=zoom>minimum+(camera:GetMaxZoom()-minimum)*FAR_ZOOM
        end)
        return far,zoom
    end
    function self:Frame(delta)
        local scene=self.scene
        if not scene then return end
        -- Another player's map must never show ours: hide at once, the next Sync decides.
        local foreign=GetFocusArmy()~=self.army
        self.foreign=foreign
        self.clock=self.clock+delta
        for _,ring in ipairs(scene.rings) do
            if ring.shown and ring.radius then
                ring.shown=ring.shown+(ring.radius-ring.shown)*math.min(1,delta*3)
            end
        end
        for _,place in ipairs(self.places) do
            if place.fill then place.fill=place.fill+delta; if place.fill>=1.2 then place.fill=nil end end
        end
        local visible=false; local near=false; local farVisible=false; local failed=false
        for _,layer in pairs(self.layers) do
            local view=layer.view
            if foreign or not Usable(view) or ViewHidden(view) then HideLayer(layer)
            else
                visible=true
                layer.usedCircles=0; layer.usedLines=0
                local far,zoom=Zoom(view)
                if far then farVisible=true else near=true end
                local mark=math.max(far and 2.2 or 1.2,math.min(5,zoom*0.015))
                DrawTracks(layer,scene,mark,far)
                DrawZone(layer,scene)
                -- Circles and squad places may still yield to strategic view;
                -- route geometry and its direction marks do not.
                if not far then DrawRings(layer,scene,mark); DrawPlaces(layer) end
                HideFrom(layer.circles,layer.usedCircles+1); HideFrom(layer.lines,layer.usedLines+1)
                if not DrawLabels(layer,scene) then failed=true; HideLayer(layer) end
            end
        end
        -- A near view wins if both kinds of view exist: never double-draw a
        -- native icon. With only strategic views, show the pooled fallback.
        -- A dead view fails closed for the pooled meshes as well.
        UpdateMeshVisibility(scene,foreign or not visible or failed,farVisible and not near)
    end
    -- A failed frame is hidden and tried again in a second; three lines in the log at most.
    local function SafeFrame(delta)
        if self.retry>0 then
            self.retry=self.retry-delta
            for _,layer in pairs(self.layers) do pcall(HideLayer,layer) end
            HideMeshes()
            return
        end
        local started=Perf and Perf.Now and Perf.Now()
        local ok,err=pcall(self.Frame,self,delta)
        if started then Perf.Add('map_frame',Perf.Since(started)) end
        if not ok then
            self.retry=1; Warn('marker_disabled: '..tostring(err))
            for _,layer in pairs(self.layers) do pcall(HideLayer,layer) end
            HideMeshes()
        end
    end
    function self:Update(scene,army)
        self.ledger.updates=self.ledger.updates+1
        if not scene or (table.getn(scene.points)==0 and table.getn(scene.tracks or {})==0 and not scene.zone) then
            if self.scene then self:Clear() end
            self:Log(scene); return
        end
        if self.key~=scene.key then self:Clear(); self.key=scene.key end
        self.army=army; self.foreign=GetFocusArmy()~=army
        Library(); PlaceIcons(scene.points); KeepState(scene); self.scene=scene
        local present={}
        for _,view in pairs(import('/lua/ui/game/worldview.lua').GetWorldViews()) do
            if Usable(view) and ViewDepth(view)~=nil then
                present[view]=true
                if not self.layers[view] then
                    self.layers[view]={view=view,shapes=HasShapes(view),labels={},circles={},lines={},usedCircles=0,usedLines=0}
                end
            end
        end
        for view,layer in pairs(self.layers) do
            if not present[view] then DropLayer(layer); self.layers[view]=nil end
        end
        if not self.driver then
            local driver=import('/lua/maui/group.lua').Group(GetFrame(0))
            driver.Left:Set(GetFrame(0).Left); driver.Top:Set(GetFrame(0).Top)
            driver.Width:Set(1); driver.Height:Set(1); driver:DisableHitTest(); self.driver=driver
            Made('frame_drivers')
            local elapsed=0
            driver.OnFrame=function(_,delta)
                elapsed=elapsed+(delta or 1/30)
                if elapsed<1/30 then return end
                local passed=elapsed; elapsed=0
                SafeFrame(passed)
            end
            driver:SetNeedsFrameUpdate(true)
        end
        SafeFrame(0)
        self:Log(scene)
    end
    -- One line when the picture changes in kind, so that a log shows what was drawn.
    function self:Log(scene)
        local text='mode=none'
        if scene then
            local icons,layers=0,0
            for _,p in ipairs(scene.points) do if p.icon then icons=icons+1 end end
            for _ in pairs(self.layers) do layers=layers+1 end
            text='mode='..scene.mode..' points='..table.getn(scene.points)..' icons='..icons..' rings='..table.getn(scene.rings)
                ..' tracks='..table.getn(scene.tracks)..' zone='..tostring(scene.zone and scene.zone.shape or 'none')
                ..' allyTracks='..tostring(scene.allyTracks or 0)..' places='..table.getn(self.places)..' hidden='..scene.hidden..' views='..layers
        end
        if text==self.logged or self.logs>=60 then return end
        self.logged=text; self.logs=self.logs+1
        LOG('[PSG_PLAYTEST_UI] marker_state '..text..(self.logs==60 and ' (last line)' or ''))
    end
    return self
end
function GetMapMarkers() return Module end
return Module
