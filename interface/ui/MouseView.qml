import QtQuick
import QtQuick.Shapes
import QtQuick3D
import QtQuick3D.AssetUtils

Item {
    id: root
    clip: true
    property bool running: true
    property bool genericModel: true
    property url modelFile: ""
    property var parts: []
    property bool whiteShell: false
    property int selected: 0
    property int hovered: 0
    property var numbers: [1,2,3,4,5]  // Um por botão que o mouse tem, conforme a HarknessHIDLib.
    property var extras: []            // Lugar do botão 9 em diante no modelo genérico.
    // Metade das caixas de cada lado, centralizadas; com muitos botões elas ficam mais baixas.
    readonly property var sides: {
        // Peças com acabamento próprio seguem a numeração comum: 5 (Avançar) fica à frente do 4, e as linhas não se cruzam.
        let l=(finished ? [1,6,5,4] : [1,6,4,5]).filter(n=>has(n)), r=[2,3,7,8].filter(n=>has(n))
        for(let n of numbers) if(n>8) (l.length<=r.length ? l : r).push(n)
        return [l,r]
    }
    readonly property int rows: Math.max(sides[0].length,sides[1].length)
    readonly property real pitchY: Math.min(70,(height-64)/Math.max(1,rows))
    readonly property real tagHeight: wide ? Math.min(50,pitchY-6) : Math.min(28,pitchY-4)
    readonly property bool twoLines: tagHeight>=42
    function has(n) { return numbers.indexOf(n)>=0 }
    property color previewColor: "#1fc878"
    property string effect: "Off"
    property real brightness: 1
    // A roda tem luz própria em alguns mouses, com cor e efeito separados da luz principal.
    property bool wheelOwn: false
    property color wheelColor: "#1fc878"
    property string wheelEffect: "Off"
    property real angle: 0
    property real pitch: 0
    property real distance: 235
    property real panX: 0
    property real panY: 0
    property real phase: 0
    property real speed: 1
    property int direction: 1
    property bool logoOn: true
    property bool wheelOn: true
    property int physical: 0
    property int focused: 0
    property bool still: false  // Ao carregar, a posição inicial aparece pronta, sem animação.
    // Modelo com manifesto (<id>.parts.json): zonas de luz, botões e roda ligados pelo nome das peças.
    property var manifest: []
    property bool bound: false
    // O modelo só aparece com os materiais definitivos: mostrá-lo antes faria a placa preparar tudo duas vezes.
    property bool settled: false
    property int tries: 0
    signal missing()
    // Acabamento do plástico: fosco claro, sem reflexo, escolhido pelo usuário. As cores são só do M719; outro modelo mantém as do arquivo.
    // Cada peça tem um tom: corpo, botões de cima, laterais e botões menores não se misturam em um branco só.
    readonly property var look: ({rough:1, spec:.02, shell:"#e4e1e0", key:"#eeebea", side:"#bfbec3", small:"#d3d2d5", seam:"#3f3f46", core:"#34343a"})
    function shade(name) {
        return /^(grip|btn_0[456])/.test(name) ? (name[0]==="g" ? look.side : look.small) : /^btn_0[78]/.test(name) ? look.small : /^btn/.test(name) ? look.key : look.shell
    }
    Component { id: plastic; CustomMaterial {
        shadingMode: CustomMaterial.Shaded
        vertexShader: "fotos/modelos3d/plastico.vert"
        fragmentShader: "fotos/modelos3d/plastico.frag"
        property color tom: root.look.shell
        property real densidade: 1500  // Grãos por metro: cerca de 0,7 mm cada.
        property real relevo: .10
    } }
    // Outro mouse traz cor e acabamento por peça no manifesto. O M719 não usa isto: fica só com "look".
    readonly property var finishes: ({
        "fosco":        {rough:1,   spec:.02, grain:1500, relief:.10},
        "fosco-grosso": {rough:1,   spec:.02, grain:1000, relief:.18},
        "acetinado":    {rough:.45, spec:.3},
        "brilhante":    {rough:.18, spec:.5},
        "borracha":     {rough:.9,  spec:.08}})
    readonly property bool finished: !whiteShell && manifest.some(p=>!!p.acabamento)
    Component { id: solid; PrincipledMaterial {} }
    function finish(kind, tint) {
        let f=finishes[kind]
        let m=f.grain ? plastic.createObject(turn,{tom:tint, densidade:f.grain, relevo:f.relief})
                      : solid.createObject(turn,{baseColor:tint, roughness:f.rough, specularAmount:f.spec})
        whites.push(m)
        return m
    }
    property var shells: []
    property var whites: []
    function white(tint) { let m=plastic.createObject(turn,{tom:tint}); whites.push(m); return m }
    property var seams: []
    property var cores: []
    function dress() {
        if(whiteShell) for(let m of cores) m.baseColor=look.core
        for(let s of shells) {
            if(whiteShell) s.node.materials=[white(shade(s.name))]
            else { s.mat.roughness=look.rough; s.mat.specularAmount=look.spec }
        }
        for(let m of seams) { if(whiteShell) m.baseColor=look.seam; m.roughness=1; m.specularAmount=0 }
        if(whiteShell) for(let k of keys) if(k.own) {
            k.base=shade(k.name)
            k.node.materials=[white(Qt.binding(()=>k.tint))]
        }
        if(finished) {
            for(let q of painted) q.node.materials=[finish(q.kind,q.tint)]
            for(let k of keys) if(k.own && k.kind) k.node.materials=[finish(k.kind,Qt.binding(()=>k.tint))]
        }
    }
    property var painted: []
    property var keys: []
    property var zones: []
    property var anchors3d: []
    property real wheelTurn: 0
    // Tempo fixo: por mais que se gire, a peça alcança a mão em 70 ms, sem formar fila.
    Behavior on wheelTurn { SmoothedAnimation { velocity: -1; duration: 70 } }
    property real yawSmooth: angle
    property real pitchSmooth: pitch
    property real zoomSmooth: distance
    property real xSmooth: panX
    property real ySmooth: panY
    Behavior on yawSmooth { enabled: !root.still; SmoothedAnimation { velocity: 240; maximumEasingTime: 90 } }
    Behavior on pitchSmooth { enabled: !root.still; SmoothedAnimation { velocity: 170; maximumEasingTime: 90 } }
    Behavior on zoomSmooth { enabled: !root.still; NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
    Behavior on xSmooth { enabled: !root.still; SmoothedAnimation { velocity: 130 } }
    Behavior on ySmooth { enabled: !root.still; SmoothedAnimation { velocity: 130 } }
    // Palco: fundo da paleta do app, halo na cor da luz do aparelho e sombra de apoio.
    readonly property bool wide: width>=720
    property var names: []
    property var actions: []
    property color halo: effect==="Off" || (bound && !zones.length) ? "#5c4aff" : led
    component Blob: Shape {
        id: blob
        property color tone
        property real strength: 1
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: -1
            fillGradient: RadialGradient {
                centerX: blob.width/2; centerY: blob.height/2; centerRadius: blob.width/2
                focalX: centerX; focalY: centerY
                GradientStop { position: 0; color: Qt.rgba(blob.tone.r,blob.tone.g,blob.tone.b,blob.strength) }
                GradientStop { position: .45; color: Qt.rgba(blob.tone.r,blob.tone.g,blob.tone.b,blob.strength*.42) }
                GradientStop { position: 1; color: Qt.rgba(blob.tone.r,blob.tone.g,blob.tone.b,0) }
            }
            PathRectangle { width: blob.width; height: blob.height }
        }
    }
    Rectangle { anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#171821" }
            GradientStop { position: 1; color: "#0b0c12" }
        }
    }
    Blob { width: root.height*1.7; height: width; anchors.centerIn: parent; tone: root.halo; strength: .42 }
    Blob { width: root.height*.85; height: width; x: (root.width-width)/2; y: root.height*.86-height/2; tone: "#000000"; strength: .75
        transform: Scale { origin.y: root.height*.425; yScale: .22 } }

    signal chosen(int number)
    function focusButton(n) {
        selected=n
        let k=anchors3d[n-1]
        if(bound && whiteShell && n<=8) {
            angle=[34, 26, 12, 14, 58, 58, 60, 22, 22][n]
            pitch=[-38, -30, -30, -10, -14, -14, -16, -24, -20][n]
        } else if(bound && k) {
            // Outro modelo com peças numeradas: a posição da peça diz de que lado olhar.
            let p=turn.mapPositionFromNode(k.node,k.mid), half=(loader.bounds.maximum.x-loader.bounds.minimum.x)*loader.fit/2
            let side=Math.abs(p.x)>half*.78
            angle=side ? (p.x<0 ? 58 : -58) : p.x<-half*.2 ? 26 : 14
            pitch=side ? -14 : p.y>20 ? -30 : -22
        } else if(n>8) {
            let p=extras[n-9]
            angle=48+p[1]*.3; pitch=-6-p[2]*1.2
        } else {
            angle=[0, -13, 13, 0, 46, 49, 43, 0, 0][n]
            pitch=[0, -8, -8, -18, -8, 8, -16, -9, 9][n]
        }
    }
    // Única entrada que move o mouse, em qualquer modelo. A mesma caixa outra vez volta à posição inicial.
    // Escolher não é apertar: a animação de clique é só do botão real, em physical.
    function clickButton(n) {
        if(!has(n)) return
        if(focused===n) restart()
        else { focused=n; focusButton(n) }
        selected=n
        chosen(n)
    }

    function restart() { focused=0; if(bound) recenter(); else { angle=0; pitch=0 } }
    function findPart(o, name) {
        if(!o) return null
        if(o.objectName===name) return o
        let c=o.children || []
        for(let i=0;i<c.length;i++) { let r=findPart(c[i],name); if(r) return r }
        return null
    }
    function bind() {
        for(let k of keys) k.destroy()
        for(let m of whites) m.destroy()
        whites=[]; painted=[]
        keys=[]; zones=[]; anchors3d=[]; shells=[]; seams=[]; cores=[]; bound=false
        if(genericModel || loader.status!==RuntimeLoader.Success || !manifest.length) { settled=loader.status===RuntimeLoader.Success; return }
        // Logo depois de abrir ou trocar o arquivo, as peças ainda não têm tamanho: espera para não errar o lugar dos botões.
        for(let p of manifest) {
            let node=p.botao ? findPart(loader,p.node) : null
            if(node && node.bounds.maximum.minus(node.bounds.minimum).length()===0) { settled=++tries>50; waiting.start(); return }
        }
        let ks=[], zs=[], pts=[], cs=[], js=[], es=[], ps=[]
        for(let p of manifest) {
            let node=findPart(loader,p.node)
            if(!node) continue
            if(node.materials.length && p.material==="MAT_shell" && !p.botao) cs.push({node:node, name:p.node, mat:node.materials[0]})
            if(node.materials.length && p.material==="MAT_seam") js.push(node.materials[0])
            if(node.materials.length && p.material==="MAT_core") es.push(node.materials[0])
            if(finished && p.acabamento && !p.botao && !p.zona_rgb && node.materials.length)
                ps.push({node:node, kind:p.acabamento, tint:p.cor ? Qt.color(p.cor) : node.materials[0].baseColor})
            if(p.zona_rgb && node.materials.length) {
                let m=node.materials[0]
                zs.push({name:p.zona_rgb, mat:m, map:m.emissiveMap})
            }
            if(!p.botao) continue
            let a=node.bounds.minimum, b=node.bounds.maximum, d=p.pressao_mm || [0,0,0]
            // O manifesto usa os eixos do arquivo; a peça pode estar girada em relação a eles.
            let up=node.mapDirectionFromNode(loader,Qt.vector3d(0,0,1)), front=node.mapDirectionFromNode(loader,Qt.vector3d(0,1,0))
            let size=b.minus(a), mid=a.plus(b).times(.5)
            let ahead=mid.dotProduct(front)
            let deep=Math.abs(size.x*up.x)+Math.abs(size.y*up.y)+Math.abs(size.z*up.z)
            // A origem da peça é o eixo mecânico: longe do centro, o botão é uma alavanca e inclina.
            ks.push(keyMaker.createObject(root,{node:node,name:p.node,number:p.botao,x0:node.x,y0:node.y,z0:node.z,r0:node.eulerRotation.x,
                                                travel:node.parent.mapDirectionFromNode(loader,Qt.vector3d(d[0],d[1],d[2])),lever:ahead>.01,spin:p.giro!==undefined,
                                                own:!p.zona_rgb,base:finished && p.cor ? Qt.color(p.cor) : node.materials[0].baseColor,
                                                kind:finished && p.acabamento || "",rough:look.rough}))
            pts[p.botao-1]={node:node,mid:mid.plus(up.times(deep*(ahead>.01 ? .1 : .4)))}
        }
        keys=ks; zones=zs; anchors3d=pts; shells=cs; seams=js; cores=es; painted=ps; bound=ks.length>0 || zs.length>0
        dress()
        focused=0; still=true
        if(bound) recenter()
        still=false
        paint()
        settled=true
    }
    Timer { id: waiting; interval: 40; onTriggered: root.bind() }
    function recenter() { angle=34; pitch=-38; distance=218; panY=5 }
    function mix(a,b,t) { return Qt.rgba(a.r+(b.r-a.r)*t,a.g+(b.g-a.g)*t,a.b+(b.b-a.b)*t,1) }
    function glow(c,k) { return Qt.vector3d(Math.pow(c.r,2.2)*k,Math.pow(c.g,2.2)*k,Math.pow(c.b,2.2)*k) }
    function paint() {
        for(let z of zones) {
            let wheel=z.name==="wheel", own=wheel && wheelOwn
            let on=(own ? wheelEffect!=="Off" : effect!=="Off" && !(effect==="Reactive" && !physical)) && (wheel ? wheelOn : z.name==="logo" ? logoOn : true)
            let shine=own ? wheelLevel : level
            let flow=on && z.map && z.name==="strip" && (effect==="Rainbow" || effect==="Wave")
            z.mat.emissiveMap=flow ? z.map : null
            if(flow) z.map.positionU=phase
            z.mat.emissiveFactor=!on ? Qt.vector3d(0,0,0) : flow ? Qt.vector3d(level,level,level) : glow(own ? wheelLed : led,wheel ? .15 : 1)
            // O difusor é claro e a luz o tinge: por mais fraca que esteja, a cor nunca vira preto.
            let off=Qt.color(wheel ? "#c4c5c8" : z.name==="logo" ? "#b4b5b9" : "#dcdde0")
            z.mat.baseColor=!on ? off : flow ? "#08090a" : mix(off,own ? wheelTone : tone,.3+.7*shine)
            z.mat.roughness=1; z.mat.specularAmount=.04
        }
    }
    onLedChanged: paint()
    onEffectChanged: paint()
    onWheelLedChanged: paint()
    onWheelEffectChanged: paint()
    onWheelOwnChanged: paint()
    onBrightnessChanged: paint()
    onPhaseChanged: if(effect==="Rainbow" || effect==="Wave") paint()
    onLogoOnChanged: paint()
    onWheelOnChanged: paint()
    onManifestChanged: Qt.callLater(bind)
    onModelFileChanged: { settled=false; tries=0; Qt.callLater(bind) }
    onGenericModelChanged: Qt.callLater(bind)
    Component {
        id: keyMaker
        QtObject {
            id: key
            property var node
            property string name
            property int number
            property real x0
            property real y0
            property real z0
            property real r0
            property vector3d travel
            property bool lever
            property bool spin
            property bool own
            property string kind
            property color base
            property real rough
            readonly property bool down: root.physical===number
            readonly property bool active: root.selected===number || root.hovered===number
            property real depth: down ? 1 : 0
            Behavior on depth { NumberAnimation { duration: key.down ? 55 : 150; easing.type: Easing.OutCubic } }
            property color tint: down ? "#ffb448" : active ? "#76e2bf" : base
            Behavior on tint { ColorAnimation { duration: key.down ? 55 : 150 } }
            property PrincipledMaterial skin: PrincipledMaterial { baseColor: key.tint; roughness: key.rough; specularAmount: root.look.spec }
            // O curso real tem menos de 1 mm: o dobro aparece na prévia sem descolar a peça.
            function place() {
                let k=depth*2/1000
                if(lever) node.eulerRotation.x=r0-depth*2
                else { node.x=x0+travel.x*k; node.y=y0+travel.y*k; node.z=z0+travel.z*k }
            }
            onDepthChanged: place()
            property real roll: spin ? root.wheelTurn : 0
            onRollChanged: if(spin) node.eulerRotation.x=r0+roll
            Component.onCompleted: if(own) node.materials=[skin]
            Component.onDestruction: if(own && node) node.materials=[]
        }
    }

    Timer { interval: 50; repeat: true; running: root.running && root.visible && (["Off","Static","Reactive"].indexOf(root.effect)<0 || root.wheelOwn && root.wheelEffect==="Breathing single")
        onTriggered: root.phase=(root.phase+1+0.018*root.speed*root.direction)%1
    }
    readonly property bool dark: effect==="Off" || (effect==="Reactive" && physical===0)
    // Um LED a 10% continua claro para o olho; a cor multiplicada por 0,1 sairia preta na tela.
    readonly property real breath: .25+.75*(1+Math.sin(phase*6.283))/2
    readonly property real level: brightness<=0 ? 0 : (.5+.5*brightness)*(effect==="Breathing single" || effect==="Pulse" ? breath : 1)
    readonly property real wheelLevel: wheelEffect==="Breathing single" ? breath : 1
    // LED branco é frio: sem isso some no plástico branco.
    function cool(c) { return mix(c,Qt.color("#b9d6ff"),c.hsvSaturation<.1 ? .5 : 0) }
    readonly property color wheelTone: cool(wheelColor)
    readonly property color wheelLed: !wheelOwn ? led : wheelEffect==="Off" ? "#242b31" : Qt.rgba(wheelTone.r*wheelLevel,wheelTone.g*wheelLevel,wheelTone.b*wheelLevel,1)
    readonly property color tone: effect==="Neon" || effect==="Rainbow" || effect==="Cycle" || effect==="Wave" ? Qt.hsva(phase,0.85,1,1) : cool(previewColor)
    property color led: dark ? "#242b31" : Qt.rgba(tone.r*level,tone.g*level,tone.b*level,1)
    Texture { id: foto; source: root.whiteShell ? "fotos/m719.webp" : "" }
    View3D {
        id: view
        anchors.fill: parent
        environment: SceneEnvironment { backgroundMode: SceneEnvironment.Transparent; antialiasingMode: SceneEnvironment.SSAA; antialiasingQuality: SceneEnvironment.High
            aoEnabled: (root.whiteShell || root.finished) && root.bound; aoStrength: 90; aoDistance: 7; aoSoftness: 30; aoSampleRate: 4; aoBias: .1 }
        PerspectiveCamera { id: camera; position: Qt.vector3d(0, 0, root.zoomSmooth); fieldOfView: 35; clipFar: 2000 }
        DirectionalLight { eulerRotation: Qt.vector3d(-35,-30,0); brightness: root.whiteShell ? .62 : .42; castsShadow: true; shadowFactor: root.whiteShell ? 70 : 45; ambientColor: root.whiteShell ? "#aeadb4" : "#c3c2c7" }
        DirectionalLight { eulerRotation: Qt.vector3d(35,140,0); brightness: .14; color: "#d9dcff" }
        DirectionalLight { eulerRotation: Qt.vector3d(-90,0,0); brightness: .1; color: "#fff6f0" }
        Node {
            id: turn
            position: Qt.vector3d(root.xSmooth,root.ySmooth,0)
            eulerRotation: Qt.vector3d(root.pitchSmooth,root.yawSmooth,0)
            Node {
                visible: root.genericModel || loader.status===RuntimeLoader.Error
                Repeater3D {
                    model: root.parts
                    delegate: Model {
                        required property int index
                        required property var modelData
                        geometry: modelData
                        property int number: index>=1 && index<=8 ? index : 0
                        property bool active: number>0 && (root.selected===number || root.hovered===number)
                        property bool lit: (index===3 && root.wheelOn) || ((index===13 || index===14) && root.logoOn) || index===12
                        visible: (!(root.whiteShell && (index===13 || index===14))) && (index<4 || index>8 || root.has(index))
                        readonly property color lamp: index===3 ? root.wheelLed : root.led
                        readonly property bool dark: (index===3 && root.wheelOwn ? root.wheelEffect : root.effect)==="Off"
                        property bool casco: root.whiteShell && [1,2,9,10].indexOf(index)>=0
                        pickable: false
                        z: number>0 && root.physical===number ? -1.6 : 0
                        Behavior on z { NumberAnimation { duration: 65 } }
                        materials: PrincipledMaterial {
                            cullMode: Material.NoCulling
                            baseColorMap: casco || (root.whiteShell && index===3 && dark && !active && root.physical!==3) ? foto : null
                            lighting: root.whiteShell && index!==15 ? PrincipledMaterial.NoLighting : PrincipledMaterial.FragmentLighting
                            roughness: index===3 ? .75 : .42
                            baseColor: number>0 && root.physical===number ? "#ffb448" : active ? "#76e2bf" : casco ? "white" : root.whiteShell && index===0 ? "#dadce0" : root.whiteShell && index===12 && root.effect==="Off" ? "#59ceed" : root.whiteShell && index===3 && dark ? "white" : lit ? lamp :
                                (index===0 || index===11 || index===15) ? "#202429" :
                                (index>=4 && index<=8) ? (root.whiteShell ? "#d0d3da" : "#757f88") :
                                root.whiteShell ? "#e2e6e9" : "#475361"
                            emissiveFactor: lit ? Qt.vector3d(lamp.r*.45,lamp.g*.45,lamp.b*.45) : Qt.vector3d(0,0,0)
                        }
                    }
                }
            }
            Repeater3D {
                model: root.genericModel || loader.status===RuntimeLoader.Error ? root.extras : []
                delegate: Model {
                    required property int index
                    required property var modelData
                    readonly property int number: index+9
                    readonly property bool down: root.physical===number
                    source: "#Sphere"
                    visible: root.has(number)
                    position: Qt.vector3d(modelData[0],modelData[1],modelData[2])
                    scale: Qt.vector3d(.034,.076,.048)
                    materials: PrincipledMaterial {
                        roughness: .42
                        baseColor: down ? "#ffb448" : root.selected===number || root.hovered===number ? "#76e2bf" : root.whiteShell ? "#d0d3da" : "#757f88"
                    }
                }
            }
            RuntimeLoader {
                id: loader
                source: root.modelFile
                onStatusChanged: { Qt.callLater(root.bind); if(status===RuntimeLoader.Error) root.missing() }
                visible: !root.genericModel && status===RuntimeLoader.Success && root.settled
                property real sizeMax: Math.max(bounds.maximum.x-bounds.minimum.x,bounds.maximum.y-bounds.minimum.y,bounds.maximum.z-bounds.minimum.z)
                property real fit: sizeMax>0 ? 118/sizeMax : 1
                scale: Qt.vector3d(fit,fit,fit)
                position: Qt.vector3d(-(bounds.maximum.x+bounds.minimum.x)*fit/2,
                                      -(bounds.maximum.y+bounds.minimum.y)*fit/2,
                                      -(bounds.maximum.z+bounds.minimum.z)*fit/2)
            }
        }
    }
    property var points: [[-18,33,11],[18,33,11],[0,36,21],[-32,5,1],[-33,-10,1],[-31,22,1],[0,13,21],[0,0,24]]
    property bool labels: true
    function project(idx) {
        let a=points[idx] || extras[idx-8] || [0,0,0], k=root.bound && loader.fit>1 ? anchors3d[idx] : null, q=k ? turn.mapPositionFromNode(k.node,k.mid) : null
        let p=turn.sceneTransform.times(q || Qt.vector3d(a[0],a[1],a[2]))
        let f=height/(2*Math.tan(35*Math.PI/360)*(zoomSmooth-p.z))
        return Qt.point(width/2+p.x*f,height/2-p.y*f)
    }
    Repeater {
        model: (root.genericModel || root.bound) && root.labels ? root.numbers : []
        delegate: Item {
            required property int index
            required property var modelData
            property int number: modelData
            property int slot: number-1
            property point pt: root.project(slot)
            property bool leftSide: root.sides[0].indexOf(number)>=0
            property var column: root.sides[leftSide ? 0 : 1]
            // Com espaço, uma coluna de etiquetas de cada lado; estreito, só o número.
            property real targetX: root.width/2+(leftSide?-1:1)*(root.wide ? Math.min(250,root.width/2-184) : Math.min(154,root.width*.43))
            property real targetY: root.height/2-(root.rows>4 ? 8 : 0)+(column.indexOf(number)-(column.length-1)/2)*root.pitchY
            property bool active: root.selected===number || root.hovered===number || root.physical===number
            property bool hit: root.physical===number
            visible: !root.bound || !!root.anchors3d[slot]
            x: targetX; y: targetY
            Rectangle {
                width: Math.hypot(pt.x-targetX,pt.y-targetY); height: 1
                transformOrigin: Item.Left
                rotation: Math.atan2(pt.y-targetY,pt.x-targetX)*180/Math.PI
                color: hit ? "#ffb448" : active ? "#f2f2f6" : "#5d5f6c"
                antialiasing: true
            }
            Rectangle { x: pt.x-targetX-4; y: pt.y-targetY-4; width: 8; height: 8; radius: 4; color: hit ? "#ffb448" : active ? "#f2f2f6" : "#0b0c12"; border.color: hit ? "#ffb448" : "#bfc0c9" }
            Rectangle {
                id: tag
                width: root.wide ? 168 : root.tagHeight; height: root.tagHeight; radius: root.wide ? Math.min(12,height/3) : height/2
                x: !root.wide ? -width/2 : leftSide ? -width : 0; y: -height/2
                scale: hit ? 1.04 : 1
                Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }
                color: hit ? "#ffb448" : root.selected===number ? "#f2f2f6" : root.hovered===number ? "#30323f" : "#1c1d27"
                border.color: hit ? "#ffb448" : active ? "#f2f2f6" : "#383943"
                readonly property color ink: hit || root.selected===number ? "#111218" : "#f5f5f7"
                Accessible.role: Accessible.Button
                Accessible.name: number+" "+(root.names[slot]||"")+" "+(root.actions[slot]||"")
                Text {
                    x: root.wide ? 12 : (tag.width-width)/2; anchors.verticalCenter: parent.verticalCenter
                    text: root.wide ? number : ("0"+number).slice(-2); color: tag.ink; opacity: root.wide ? .62 : 1
                    font.family: "Segoe UI Variable Display Semibold"; font.pixelSize: !root.wide ? 12 : root.twoLines ? 19 : 13
                }
                Column {
                    visible: root.wide
                    x: 36; width: tag.width-46; anchors.verticalCenter: parent.verticalCenter
                    Text { width: parent.width; elide: Text.ElideRight; text: (root.names[slot] || "")+(!root.twoLines && root.actions[slot] ? "  ·  "+root.actions[slot] : ""); color: tag.ink; font.family: "Segoe UI Variable Text Semibold"; font.pixelSize: root.twoLines ? 13 : 12 }
                    Text { width: parent.width; elide: Text.ElideRight; visible: root.twoLines && text!==""; text: root.actions[slot] || ""; color: tag.ink; opacity: .72; font.family: "Segoe UI Variable Text"; font.pixelSize: 12 }
                }
                MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onEntered: root.hovered=number
                    onExited: root.hovered=0
                    onClicked: root.clickButton(number)
                }
            }
        }
    }
    Text {
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 12 }
        text: "Clique em uma caixa para ver o botão de perto. Clique de novo para voltar."; color: "#abadb9"
        font.family: "Segoe UI Variable Text"; font.pixelSize: 12
    }
}
