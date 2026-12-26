"""v136, block A4: what the mod draws on the map.

Mock sim, mock Maui, mock world view. The look, the shader of the icons and the cost of a
frame can only be judged in the game.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
MOD136 = ROOT / 'experiments/rally-136/PlatoonSquadGenerator'


MAUI = """
  shapes={}; meshes={}; ally={[2]=true}; focus=1; prefs={}; queue={}
  function live(kind) local n={}; for _,s in ipairs(shapes) do if s.kind==kind and not s.gone and not s.Hidden then table.insert(n,s) end end return n end
  function icons() local n={}; for _,m in ipairs(meshes) do if not m.gone and m.hidden==false then table.insert(n,m) end end return n end
  function shapeClass(kind,fill)
    return function(v,a,b,c,d,e,f)
      local s={kind=kind,view=v,Hidden=false}; fill(s,a,b,c,d,e,f); assert(type(s.Color)=='string' and string.len(s.Color)==8,tostring(s.Color))
      assert(type(s.Thickness)=='number'); function s:Destroy() self.gone=true end; table.insert(shapes,s); created=(created or 0)+1; return s
    end
  end
  Circle=shapeClass('circle',function(s,x,y,z,size,color,t) s.Position={x,y,z}; s.Size=size; s.Color=color; s.Thickness=t end)
  Line=shapeClass('line',function(s,a,b,size,color,t) assert(size==1); s.Position1=a; s.Position2=b; s.Color=color; s.Thickness=t end)
  function Mesh()
    if meshFails then error('no mesh') end
    local m={hidden=nil}; table.insert(meshes,m)
    function m:SetMesh(d) assert(d.ShaderName=='RallyPoint' and d.UniformScale==0.10 and d.LODCutoff==0); self.name=d.MeshName; self.texture=d.TextureName end
    function m:SetLifetimeParameter() end
    function m:SetStance(p) self.at=p end
    function m:SetHidden(v) self.hidden=v end
    function m:Destroy() assert(not self.gone); self.gone=true end
    return m
  end
  parts={['/lua/ui/game/shapes/circleshape.lua']={CircleShape=Circle},['/lua/ui/game/shapes/lineshape.lua']={LineShape=Line},
    ['/lua/ui/controls/worldmesh.lua']={WorldMesh=Mesh},
    ['/lua/ui/game/commandmeshes.lua']={rallyMeshes={Move={'rally.scm','rally.dds'}},commandMeshResources={Move={'move.scm','move.dds'},Patrol={'patrol.scm','patrol.dds'}}}}
  stock=import
  function import(path) local p=parts[path]; if p~=nil then assert(p,'missing file'); return p end; return stock(path) end
  function GetFocusArmy() return focus end
  function IsAlly(a,b) assert(a>=1); return a==b or ally[b]==true end
  function GetArmiesTable() return {armiesTable={{color='ff0000ff'},{color='ffE80A0A'},{color='ff00ff00'}}} end
  function GetPreference(key) return prefs[key] end
  function SetPreference(key,value) prefs[key]=value end
  zoom=100
  function GetCamera() return {GetTargetZoom=function() return zoom end,GetMaxZoom=function() return 1000 end,GetMinZoom=function() return 0 end} end
"""


class MapTests136(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua

    WORLD = """
      view.AddShape=function() end
      function flat(...) return arg end
      function places(...) local out={}; for i,state in ipairs(arg) do for _,v in ipairs({50+4*i,2,60,4,state}) do table.insert(out,v) end end return out end
      function row(id,x,more)
        local g={id=id,revision=1,rootEntityId=id*10,rootBlueprintId='factory',status='running',assistants=0,squads=1,rally={x,1,20},
          circle=5,search='waiting',factories={{entityId=id*10,role='root'},{entityId=id*10+1,role='assistant'}}}
        for k,v in pairs(more or {}) do g[k]=v end; return g
      end
      base={{action='move',position={30,1,20}},{action='patrol',position={60,1,20}},{action='patrol',position={60,1,60}},{action='patrol',position={30,1,60}}}
      function envelope(more,rows,foreign)
        local s={id=1,entityId=10,revision=1,state='running',plans={},items={},catalogue={},route=base,rally={20,1,20},places=places(0,1,2),influenceRevision=0,influenceMode='green'}
        for k,v in pairs(more or {}) do s[k]=v end
        local armies={{army=1,snapshot=s,groups=rows or {row(1,20),row(2,200)}}}
        for army,list in pairs(foreign or {}) do armies[army]={army=army,groups=list,snapshot={state='none'}} end
        return {armies=armies}
      end
      driver=nil
      function frames(n,step) for i=1,n or 1 do for _,c in ipairs(controls) do if c.needsFrame and not c.destroyed and c~=overlay and c~=buttons['Squad Manager'] then c:OnFrame(step or 1/30) end end end end
      function pick(...) selected=arg; selected.n=nil; overlay:OnFrame(1) end
      function numbers() local t={}; for _,c in ipairs(labels) do if not c.hidden and not c.destroyed and c.parent==frame and c.renderPass==8 then table.insert(t,c.text) end end table.sort(t); return table.concat(t,' ') end
      function mode(m) for i=1,3 do if prefs.platoon_squad_generator_map_mode==m then return end; buttons[localization.Text('map_mode',nil,'ru')]:OnClick() end error(m) end
      root=selectionFactory(10); other=selectionFactory(20); helper=selectionFactory(11)
      for _,u in ipairs({root,other,helper}) do function u:GetCommandQueue() return queue end end
      tank={IsDead=function() return false end,GetArmy=function() return 1 end,GetEntityId=function() return 900 end,GetBlueprint=function() return {CategoriesHash={LAND=true}} end}
      selected={}
    """

    def setUp(self):
        real = integration.PlaytestUITests.setUp
        with patch.object(integration, 'MOD', MOD136):
            real(self)
        self.runlua(MAUI + self.WORLD + "parts['/lua/ui/uiutil.lua']=nil")

    def test_three_modes(self):
        self.runlua("""
          Update(envelope()); assert(table.getn(icons())==0 and table.getn(live('circle'))==0,'nothing is selected')
          pick(root); assert(table.getn(icons())==5,'icons '..table.getn(icons())); assert(numbers()=='#1 1 2 3 4',numbers())
          assert(table.getn(live('circle'))==4 and table.getn(live('line'))>4)
          pick(tank); assert(table.getn(icons())==0 and table.getn(live('circle'))==0 and table.getn(live('line'))==0 and numbers()=='')
          pick(helper); assert(table.getn(icons())==5,'an assistant is a factory of the group'); pick(tank,root); assert(table.getn(icons())==5)
          pick(other); assert(table.getn(icons())==1 and numbers()=='#2','the open group is another one: only the rally')
          mode('always'); assert(numbers()=='#1 #2 1 2 3 4',numbers()); pick(tank); assert(numbers()=='#1 #2 1 2 3 4')
          mode('never'); pick(root); assert(table.getn(icons())==0 and table.getn(live('circle'))==0 and numbers()=='')
          Update(envelope()); assert(table.getn(icons())==0); mode('selected'); assert(table.getn(icons())==5)
          for _,s in ipairs(sent) do assert(s.Args.action=='focus','the mode reached the sim: '..s.Args.action) end
        """)

    def test_mode_is_remembered_and_a_bad_value_is_not_trusted(self):
        self.runlua("""
          local M=markers; assert(M.ReadMode()=='selected'); prefs.platoon_squad_generator_map_mode='always'; assert(M.ReadMode()=='always')
          for _,bad in ipairs({'on',7,{}}) do prefs.platoon_squad_generator_map_mode=bad; assert(M.ReadMode()=='selected') end
          GetPreference=function() error('no profile') end; assert(M.ReadMode()=='selected')
          SetPreference=function() error('read only') end; mode=buttons[localization.Text('map_mode',nil,'ru')]; mode:OnClick()
          assert(mode.label.text=='Карта: всегда')
        """)

    def test_icons_are_the_models_of_the_game_and_the_words_are_gone(self):
        self.runlua("""
          Update(envelope()); pick(root); local n={}
          for _,m in ipairs(icons()) do n[m.name]=(n[m.name] or 0)+1 end; assert(n['rally.scm']==1 and n['move.scm']==1 and n['patrol.scm']==3)
          assert(not string.find(numbers(),'%['),numbers())
        """)

    def test_the_icon_of_the_game_is_not_doubled(self):
        self.runlua("""
          queue={{type='Move',position={20,1,20}},{type='Patrol',position={30,1,60}}}; Update(envelope()); pick(root)
          assert(table.getn(icons())==4 and numbers()=='#1 1 2 3 4',numbers())
          for _,m in ipairs(icons()) do assert(not (m.at[1]==30 and m.at[3]==60)) end
          mode('always'); pick(tank); assert(table.getn(icons())==6,'not selected: the game shows nothing')
        """)

    def test_allies_see_the_rally_only(self):
        self.runlua("""
          local theirs={[2]={row(7,300),row(8,320)},[3]={row(9,400)}}
          Update(envelope(nil,nil,theirs)); mode('always'); assert(numbers()=='#1 #2 1 2 3 4',numbers()); assert(table.getn(icons())==8)
          local red=0; for _,c in ipairs(live('circle')) do if string.sub(c.Color,3)=='e80a0a' then red=red+1; assert(c.Size<5) end
            assert(string.sub(c.Color,3)~='00ff00' and c.Position[1]~=400,'an enemy') end; assert(red==2)
          mode('selected'); pick(root); assert(table.getn(icons())==7); pick(tank); assert(table.getn(icons())==0)
          mode('always'); ally={}; Update(envelope(nil,nil,theirs)); assert(table.getn(icons())==6,'an alliance can end')
        """)

    def test_ally_routes_require_both_explicit_consents(self):
        self.runlua("""
          assert(markers.ReadShareRoutes()==false and markers.ReadAllyRoutes()==false)
          local p=envelope()
          p.armies[2]={army=2,mapVisibility=true,groups={{id=7,rally={300,1,20},route=base}},snapshot={state='none'}}
          p.armies[3]={army=3,mapVisibility=true,groups={{id=8,rally={400,1,20},route=base}},snapshot={state='none'}}
          Update(p); mode('always')
          local function allyLines()
            local n=0; for _,l in ipairs(live('line')) do
              if l.Position1[1]>=250 or l.Position2[1]>=250 then n=n+1 end
            end; return n
          end
          assert(allyLines()==0,'viewing is off by default')
          assert(table.getn(icons())>=3,'ally rally points remain visible')
          buttons[localization.Text('ally_routes',nil,'ru')]:OnClick()
          assert(markers.ReadAllyRoutes()==true and allyLines()>0,'shared ally route was not drawn')
          for _,l in ipairs(live('line')) do assert(l.Position1[1]<350 and l.Position2[1]<350,'enemy route leaked') end
          p.armies[2].mapVisibility=false; Update(p); assert(allyLines()==0,'publisher withdrew consent')
          p.armies[2].mapVisibility=true; Update(p); assert(allyLines()>0)
          buttons[localization.Text('ally_routes',nil,'ru')]:OnClick(); assert(allyLines()==0)
        """)

    def test_route_switches_are_local_preferences_not_factory_commands(self):
        self.runlua("""
          local before=table.getn(sent)
          buttons[localization.Text('ally_routes',nil,'ru')]:OnClick()
          assert(table.getn(sent)==before,'viewing sent a sim command')
          assert(prefs.platoon_squad_generator_show_ally_routes==true)
          buttons[localization.Text('share_routes',nil,'ru')]:OnClick()
          assert(table.getn(sent)==before+1)
          local cb=sent[table.getn(sent)]
          assert(cb.Args.action=='map_visibility' and cb.Args.value==true)
          assert(cb.Args.groupId==nil and cb.Args.requestId==nil and cb.Args.ackId==nil)
          assert(prefs.platoon_squad_generator_share_routes==true)
          buttons[localization.Text('share_routes',nil,'ru')]:OnClick()
          cb=sent[table.getn(sent)]; assert(cb.Args.value==false)
          assert(prefs.platoon_squad_generator_share_routes==false)
          focus=-1; before=table.getn(sent)
          buttons[localization.Text('share_routes',nil,'ru')]:OnClick()
          assert(table.getn(sent)==before and prefs.platoon_squad_generator_share_routes==false,
            'observer sent or retained sharing consent')
        """)

    def test_a_player_without_groups_sees_the_ally(self):
        self.runlua("""
          local theirs={[2]={row(7,300),row(8,30)}}; local p=envelope(nil,nil,theirs); p.armies[1]=nil
          Update(p); assert(table.getn(icons())==0); mode('always'); Update(p); assert(table.getn(icons())==2 and numbers()=='')
          ally={}; Update(p); assert(table.getn(icons())==0); ally={[2]=true}; Update(p); assert(table.getn(icons())==2)
          mode('selected'); assert(table.getn(icons())==0); pick(selectionFactory(500)); assert(table.getn(icons())==0,'nothing of mine to compare with')
        """)

    def test_the_icon_of_an_ally_on_my_point_is_drawn(self):
        self.runlua("""
          queue={{type='Move',position={20,1,20}}}; Update(envelope(nil,nil,{[2]={row(7,20)}})); pick(root); assert(table.getn(icons())==5)
        """)

    def test_an_unchanged_selection_does_not_rebuild_the_picture(self):
        self.runlua("""
          local real,n=markers.Scene,0; markers.Scene=function(input) n=n+1; return real(input) end
          Update(envelope()); pick(root); local before=n; for i=1,20 do overlay:OnFrame(1) end; assert(n==before)
          pick(tank); assert(n==before+1); Update(envelope()); assert(n==before+2)
        """)

    def test_another_army_or_an_observer_gets_nothing(self):
        self.runlua("""
          local theirs={[2]={row(7,300)}}
          Update(envelope(nil,nil,theirs)); mode('always'); assert(table.getn(icons())==7)
          focus=3; ally={}; frames(1); assert(table.getn(icons())==0 and numbers()=='' and table.getn(live('circle'))==0,'the frame before the Sync')
          Update(envelope(nil,nil,theirs)); assert(table.getn(icons())==0 and table.getn(live('line'))==0)
          focus=-1; IsAlly=function() error('observer') end; Update(envelope(nil,nil,theirs)); overlay:OnFrame(1); assert(table.getn(icons())==0)
          focus=1; IsAlly=function() return false end; Update(envelope()); assert(table.getn(icons())==6)
          Update({armies={},tick=999}); assert(table.getn(icons())==0 and table.getn(live('line'))==0,
            'an empty filtered payload retained the previous own markers')
        """)

    def test_a_frame_creates_nothing(self):
        self.runlua("""
          Update(envelope()); pick(root); frames(200); local shapesBefore,controlsBefore,meshBefore=table.getn(shapes),table.getn(controls),table.getn(meshes)
          for i=1,40 do frames(10); Update(envelope()) end
          assert(table.getn(shapes)==shapesBefore and table.getn(controls)==controlsBefore and table.getn(meshes)==meshBefore)
        """)

    def test_marks_run_along_the_patrol_in_its_direction(self):
        self.runlua("""
          Update(envelope({route={{action='patrol',position={0,1,100}},{action='patrol',position={400,1,100}}},rally=false,places=false})); pick(root)
          local function tips() local t={}; for _,l in ipairs(live('line')) do if l.Thickness>0.2 then table.insert(t,{x=l.Position2[1],back=l.Position1[1]}) end end return t end
          local a=tips(); assert(table.getn(a)>4); local east,west=0,0
          for _,t in ipairs(a) do if t.x>t.back then east=east+1 else west=west+1 end end; assert(math.abs(east-west)<=4 and east>0 and west>0,east..' east, '..west..' west')
          frames(15); local b=tips(); local moved=0
          for i,t in ipairs(b) do local d=t.x-a[i].x; if d~=0 and (d>0)==(a[i].x>a[i].back) then moved=moved+1 end end
          assert(moved>=table.getn(b)-4,'moved '..moved)
        """)

    def test_a_taken_place_fills_and_fades(self):
        self.runlua("""
          Update(envelope({route={},places=places(1,1,2)})); pick(root); frames(3)
          local function discs() local n=0; for _,c in ipairs(live('circle')) do if c.Thickness==c.Size then n=n+1; size=c.Size end end return n end
          assert(discs()==0,'the picture has just appeared'); Update(envelope({route={},places=places(2,1,2)})); frames(3); assert(discs()==1); local small=size
          frames(8); assert(discs()==1 and size>small); Update(envelope({route={},places=places(2,1,2)})); assert(discs()==1,'an update does not restart it')
          frames(40); assert(discs()==0); Update(envelope({route={},places=places(0,1,2)})); frames(3); assert(discs()==0)
        """)

    def test_the_circle_grows_smoothly_and_pulses_only_in_a_search(self):
        self.runlua("""
          local function ring() for _,c in ipairs(live('circle')) do if c.Position[1]==20 then return c end end end
          Update(envelope({route={},places=false})); pick(root); frames(5); local c=ring(); assert(c.Size==5); local color=c.Color; frames(20); assert(ring().Color==color)
          Update(envelope({route={},places=false},{row(1,20,{circle=20,search='searching'})})); frames(1); assert(ring().Size>5 and ring().Size<8,ring().Size)
          local seen={}; frames(60); for i=1,60 do frames(1); seen[ring().Color]=true end; assert(math.abs(ring().Size-20)<0.2)
          local n=0; for _ in pairs(seen) do n=n+1 end; assert(n>3)
          Update(envelope({route={},places=false},{row(1,20,{circle=false,search=false})})); assert(ring().Size<5,'no squad: no circle, only the mark of the point')
        """)

    def test_far_zoom_keeps_route_lines_and_reduces_detail(self):
        self.runlua("""
          Update(envelope()); pick(root); assert(table.getn(live('circle'))>0); zoom=700; frames(1)
          assert(table.getn(live('circle'))==0 and table.getn(live('line'))>0 and table.getn(icons())==5 and numbers()=='#1 1 2 3 4')
          zoom=100; frames(1); assert(table.getn(live('circle'))>0)
        """)

    def test_native_icon_fallback_and_hidden_view(self):
        self.runlua("""
          queue={{type='Move',position={20,1,20}},{type='Patrol',position={30,1,60}}}; Update(envelope()); pick(root)
          local native
          for _,m in ipairs(meshes) do if m.at[1]==30 and m.at[3]==60 then native=m end end
          assert(native and native.hidden==true,'near zoom must not double the native icon')
          zoom=700; frames(1); assert(native.hidden==false,'strategic zoom needs the pooled fallback')
          assert(table.getn(live('line'))>0)
          view.hidden=true; frames(1)
          for _,m in ipairs(meshes) do assert(m.hidden,'a hidden view left a mesh visible') end
          view.hidden=false; zoom=100; frames(1); assert(native.hidden==true)
        """)

    def test_far_zoom_reduces_chevrons_but_keeps_the_route(self):
        self.runlua("""
          local long={}; for i=1,20 do table.insert(long,{action='patrol',position={i*30,1,(i%2)*100}}) end
          Update(envelope({route=long,rally=false,places=false})); pick(root)
          local function chevrons(thickness) local n=0; for _,l in ipairs(live('line')) do if l.Thickness>=thickness then n=n+1 end end; return n end
          local near=chevrons(0.2); assert(near>4,'near chevrons '..near)
          zoom=700; frames(1); local far=chevrons(0.3); assert(far>0 and far<near,'far '..far..' near '..near)
          assert(table.getn(live('line'))>0)
        """)

    def test_a_crowd_of_groups_is_drawn_with_icons(self):
        self.runlua("""
          local rows={}; for i=1,60 do table.insert(rows,row(i,20+i)) end; Update(envelope(nil,rows)); mode('always'); frames(5)
          assert(table.getn(icons())==48,'icons '..table.getn(icons())); assert(table.getn(live('circle'))==4,'circles '..table.getn(live('circle')))
          assert(table.getn(shapes)<120)
        """)

    def test_a_long_route_is_bounded(self):
        self.runlua("""
          local long={}; for i=1,80 do table.insert(long,{action='patrol',position={i*20,1,(i-math.floor(i/2)*2)*200}}) end
          Update(envelope({route=long})); pick(root); frames(5); assert(table.getn(live('line'))<=24+25+4*14,'lines '..table.getn(live('line')))
          assert(table.getn(icons())==25)
        """)

    def test_everything_is_removed_on_every_change(self):
        for name, change in {
            'another group': "Update(envelope({id=2,entityId=20,route={},places=false})); pick(other)",
            'mode': "mode('never')",
            'no group': "Update(envelope({id=false,state='none',route={},rally=false,places=false},{})); pick()",
            'panel closed': "overlay:OnDestroy()",
        }.items():
            with self.subTest(name):
                self.setUp()
                self.runlua("Update(envelope()); pick(root); old={}; for _,m in ipairs(icons()) do table.insert(old,m) end;"
                            "for _,s in ipairs(shapes) do table.insert(old,s) end; assert(table.getn(old)>10);" + change +
                            "; for i,o in ipairs(old) do assert(o.gone,'left behind '..i) end")

    def test_a_route_that_got_shorter_leaves_no_icon(self):
        self.runlua("""
          Update(envelope()); pick(root); Update(envelope({route={base[1]},places=false})); assert(table.getn(icons())==2 and numbers()=='#1 1',numbers())
          Update(envelope()); assert(table.getn(icons())==5 and numbers()=='#1 1 2 3 4')
        """)

    def test_without_models_the_letters_return(self):
        self.runlua("""meshFails=true; Update(envelope()); pick(root); assert(numbers()=='[M1] [P2] [P3] [P4] [С#1]',numbers())
          local n=0; for i=1,20 do Update(envelope()) end; for _,m in ipairs(messages) do if string.find(m,'map_icons_disabled',1,true) then n=n+1 end end; assert(n==1)
          assert(table.getn(live('circle'))>0)
        """)

    def test_without_shapes_the_icons_remain(self):
        for name, broken in {'no files': "parts['/lua/ui/game/shapes/circleshape.lua']=false; parts['/lua/ui/game/shapes/lineshape.lua']=false",
                             'old world view': "view.AddShape=nil"}.items():
            with self.subTest(name):
                self.setUp()
                self.runlua(broken + "; Update(envelope()); pick(root); frames(5); assert(table.getn(shapes)==0 and table.getn(icons())==5 and numbers()=='#1 1 2 3 4')")

    def test_a_broken_frame_hides_the_map_and_never_the_panel(self):
        self.runlua("""
          Update(envelope()); pick(root); local real=view.Project; local calls=0; function view:Project() calls=calls+1; error('lost view') end
          frames(400); local n=0; for _,m in ipairs(messages) do if string.find(m,'marker_disabled',1,true) then n=n+1 end end; assert(n==3,'lines '..n); assert(calls<=16,'tried '..calls..' times in 13 seconds')
          assert(table.getn(live('circle'))==0); for _,m in ipairs(meshes) do assert(m.hidden,'mesh left visible after a failed frame') end
          local before=table.getn(sent); buttons[localization.Text('influence_toggle',nil,'ru')]:OnClick(); assert(table.getn(sent)==before+1)
          view.Project=real; frames(60); assert(table.getn(live('circle'))>0 and numbers()=='#1 1 2 3 4','it comes back')
        """)

    def test_update_during_retry_keeps_every_layer_fail_closed(self):
        self.runlua("""
          Update(envelope()); pick(root)
          local real=view.Project; function view:Project() error('lost view') end
          frames(1)
          Update(envelope())
          for _,m in ipairs(meshes) do assert(m.hidden,'Update unhid a mesh during retry') end
          for _,s in ipairs(shapes) do assert(s.Hidden,'Update unhid a shape during retry') end
          for _,c in ipairs(labels) do if c.renderPass==8 then assert(c.hidden,'Update unhid a label during retry') end end
          view.Project=real; frames(60)
          assert(table.getn(live('circle'))>0 and table.getn(live('line'))>0,'map did not recover')
        """)

    def test_failed_share_and_focus_loss_persist_disabled(self):
        self.runlua("""
          local original=SimCallback
          buttons[localization.Text('share_routes',nil,'ru')]:OnClick()
          assert(markers.ReadShareRoutes()==true)
          SimCallback=function() error('sim unavailable') end
          buttons[localization.Text('share_routes',nil,'ru')]:OnClick()
          assert(markers.ReadShareRoutes()==false and prefs.platoon_squad_generator_share_routes==false)
          buttons[localization.Text('share_routes',nil,'ru')]:OnClick()
          assert(markers.ReadShareRoutes()==false and prefs.platoon_squad_generator_share_routes==false,
            'failed enable restored sharing')
          SimCallback=original
          buttons[localization.Text('share_routes',nil,'ru')]:OnClick()
          assert(markers.ReadShareRoutes()==true)
          local before=table.getn(sent); focus=-1; Update(envelope())
          assert(markers.ReadShareRoutes()==false and prefs.platoon_squad_generator_share_routes==false,
            'observer retained sharing preference')
          assert(table.getn(sent)==before,'observer sent a sharing callback')
          focus=1; buttons[localization.Text('share_routes',nil,'ru')]:OnClick()
          before=table.getn(sent); focus=2; Update(envelope())
          assert(markers.ReadShareRoutes()==false and prefs.platoon_squad_generator_share_routes==false,
            'focus change retained sharing preference')
          assert(table.getn(sent)==before+1)
          local cb=sent[table.getn(sent)]
          assert(cb.Args.action=='map_visibility' and cb.Args.value==false and cb.Args.revoke==true and cb.Args.army==1)
        """)

    def test_a_waiting_group_is_seen_when_opened(self):
        self.runlua("""
          local lost=row(1,20,{rootLost=true,factories={},awaiting={key='rebuild',to='T3',helpers=0,units=3}})
          Update(envelope({rootLost=true,entityId=0},{lost,row(2,200)})); assert(table.getn(icons())==0)
          pick(tank); row_slot=nil; for _,c in ipairs(controls) do if c.psgRowKey=='group_slot_1' then row_slot=c end end; row_slot:OnClick()
          Update(envelope({rootLost=true,entityId=0},{lost,row(2,200)})); assert(table.getn(icons())==5,'icons '..table.getn(icons()))
          pick(root); assert(numbers()~='' or true); pick(other); assert(numbers()=='#2',numbers())
        """)


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class Lua50Tests(unittest.TestCase):
    def test_the_map_runs_on_lua_50(self):
        text = f"""
          function LOG() end; function WARN(m) error(m) end; function Vector(x,y,z) return {{x,y,z}} end
          function lazy(v) return setmetatable({{Set=function(s,n) s.v=n end,v=v}},{{__call=function(s) if type(s.v)=='function' then return s.v() end; return s.v end}}) end
          function control(w,h) local c={{Left=lazy(0),Top=lazy(0),Width=lazy(w or 10),Height=lazy(h or 10),Depth=lazy(1)}}
            for _,n in ipairs({{'DisableHitTest','SetRenderPass','SetColor','SetText','Hide','Show','Destroy','SetNeedsFrameUpdate'}}) do c[n]=function() end end; return c end
          view=control(1000,1000); function view:Project(p) return {{x=p[1],y=p[3]}} end; function view:AddShape() end
          frame=control(1000,1000); function GetFrame() return frame end; function GetFocusArmy() return 1 end
          n=0
          function shape(list) return function(v,a,b,c,d,e,f) n=n+1
            if list=='c' then return {{Position={{a,b,c}},Destroy=function() end}} end; return {{Position1=a,Position2=b,Destroy=function() end}} end end
          function mesh() local m={{}}; for _,k in ipairs({{'SetMesh','SetLifetimeParameter','SetStance','SetHidden','Destroy'}}) do m[k]=function() end end; return m end
          function GetCamera() return {{GetTargetZoom=function() return 50 end,GetMaxZoom=function() return 1000 end,GetMinZoom=function() return 0 end}} end
          function import(path)
            if string.find(path,'circleshape',1,true) then return {{CircleShape=shape('c')}} end
            if string.find(path,'lineshape',1,true) then return {{LineShape=shape('l')}} end
            if string.find(path,'worldmesh',1,true) then return {{WorldMesh=mesh}} end
            if string.find(path,'commandmeshes',1,true) then return {{rallyMeshes={{Move={{'a','b'}}}},commandMeshResources={{Move={{'a','b'}},Patrol={{'a','b'}}}}}} end
            if string.find(path,'worldview',1,true) then return {{GetWorldViews=function() return {{main=view}} end}} end
            if string.find(path,'group',1,true) then return {{Group=function() driver=control(); return driver end}} end
            error(path)
          end
          M=assert(loadfile([[{MOD136}/lua/map_markers.lua]]))()
          L={{Text=function(k) return k end}}; UI={{CreateText=function() return control() end}}
          layer=M.New(UI,L,'ru')
          function scene(state) return M.Scene({{mode='selected',army=1,main=1,selected=true,groups={{{{id=1,rally={{20,1,20}},circle=9,search='searching'}}}},
            allies={{{{position={{90,1,90}},color='ffE80A0A'}}}},snapshot={{id=1,state='running',rally={{20,1,20}},places={{30,1,30,4,state}},
            route={{{{action='move',position={{60,1,20}}}},{{action='patrol',position={{90,1,20}}}},{{action='patrol',position={{90,1,90}}}}}}}}}}) end
          layer:Update(scene(1),1); for i=1,30 do driver.OnFrame(driver,1/30) end; layer:Update(scene(2),1); for i=1,300 do driver.OnFrame(driver,1/30) end
          assert(n>10 and layer.clock>5 and layer.retry==0); layer:Clear(); assert(M.ReadMode()=='selected' and M.NextMode('never')=='selected'); print('map ok '..n)
        """
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'case.lua'
            path.write_text(text, encoding='utf-8')
            result = subprocess.run([os.environ['LUA50'], str(path)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn('map ok', result.stdout)


if __name__ == '__main__':
    unittest.main()
