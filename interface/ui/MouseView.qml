import QtQuick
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
    property int buttons: 5
    property color previewColor: "#5dde89"
    property string effect: "Off"
    property real brightness: 1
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
    property int pressed: 0
    property real yawSmooth: angle
    property real pitchSmooth: pitch
    property real zoomSmooth: distance
    property real xSmooth: panX
    property real ySmooth: panY
    Behavior on yawSmooth { SmoothedAnimation { velocity: 240; maximumEasingTime: 90 } }
    Behavior on pitchSmooth { SmoothedAnimation { velocity: 170; maximumEasingTime: 90 } }
    Behavior on zoomSmooth { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
    Behavior on xSmooth { SmoothedAnimation { velocity: 130 } }
    Behavior on ySmooth { SmoothedAnimation { velocity: 130 } }
    Rectangle { anchors.fill: parent; radius: 17
        gradient: Gradient {
            GradientStop { position: 0; color: "#29333e" }
            GradientStop { position: 1; color: "#141b23" }
        }
    }
    
    signal chosen(int number)
    function focusButton(n) {
        selected=n
        angle=[0, -13, 13, 0, 46, 49, 43, 0, 0][n]
        pitch=[0, -8, -8, -18, -8, 8, -16, -9, 9][n]
    }
    function clickButton(n) { pressed=n; releaseTimer.restart(); focusButton(n); chosen(n) }

    Timer { id: releaseTimer; interval: 130; onTriggered: root.pressed=0 }
    Timer { interval: 50; repeat: true; running: root.running && root.visible && root.effect!=="Off" && root.effect!=="Static" && root.effect!=="Reactive"
        onTriggered: root.phase=(root.phase+1+0.018*root.speed*root.direction)%1
    }
    property color led: effect==="Off" || (effect==="Reactive" && pressed===0) ? "#242b31" :
        (effect==="Neon" || effect==="Rainbow" || effect==="Cycle" || effect==="Wave") ?
        Qt.hsva(phase,0.85,brightness,1) :
        Qt.rgba(previewColor.r*brightness*(effect==="Breathing single" || effect==="Pulse" ? 0.25+0.75*(1+Math.sin(phase*6.283))/2 : 1),
                previewColor.g*brightness,previewColor.b*brightness,1)
    Texture { id: foto; source: root.whiteShell ? "fotos/m719.webp" : "" }
    View3D {
        id: view
        anchors.fill: parent
        environment: SceneEnvironment { backgroundMode: SceneEnvironment.Transparent; antialiasingMode: SceneEnvironment.MSAA; antialiasingQuality: SceneEnvironment.Medium }
        PerspectiveCamera { id: camera; position: Qt.vector3d(0, 0, root.zoomSmooth); fieldOfView: 35; clipFar: 2000 }
        DirectionalLight { eulerRotation: Qt.vector3d(-35,-30,0); brightness: 1.12; castsShadow: true }
        DirectionalLight { eulerRotation: Qt.vector3d(35,140,0); brightness: 0.72 }
        Node {
            id: turn
            position: Qt.vector3d(root.xSmooth,root.ySmooth,0)
            eulerRotation: Qt.vector3d(root.pitchSmooth,root.yawSmooth,0)
            Node {
                visible: root.genericModel || loader.status!==RuntimeLoader.Success
                Repeater3D {
                    model: root.parts
                    delegate: Model {
                        required property int index
                        required property var modelData
                        geometry: modelData
                        property int number: index>=1 && index<=8 ? index : 0
                        property bool active: number>0 && (root.selected===number || root.hovered===number)
                        property bool lit: (index===3 && root.wheelOn) || ((index===13 || index===14) && root.logoOn) || index===12
                        visible: (!(root.whiteShell && (index===13 || index===14))) && (index!==6 && index!==7 && index!==8 || root.buttons===8)
                        property bool casco: root.whiteShell && [1,2,9,10].indexOf(index)>=0
                        pickable: false
                        z: number>0 && (root.pressed===number) ? -1.6 : 0
                        Behavior on z { NumberAnimation { duration: 65 } }
                        materials: PrincipledMaterial {
                            cullMode: Material.NoCulling
                            baseColorMap: casco || (root.whiteShell && index===3 && root.effect==="Off" && !active && root.physical!==3) ? foto : null
                            lighting: root.whiteShell && index!==15 ? PrincipledMaterial.NoLighting : PrincipledMaterial.FragmentLighting
                            roughness: index===3 ? .75 : .42
                            baseColor: number>0 && root.physical===number ? "#ffb448" : active ? "#76e2bf" : casco ? "white" : root.whiteShell && index===0 ? "#dadce0" : root.whiteShell && index===12 && root.effect==="Off" ? "#59ceed" : root.whiteShell && index===3 && root.effect==="Off" ? "white" : lit ? root.led :
                                (index===0 || index===11 || index===15) ? "#202429" :
                                (index>=4 && index<=8) ? (root.whiteShell ? "#d0d3da" : "#757f88") :
                                root.whiteShell ? "#e2e6e9" : "#475361"
                            emissiveFactor: lit ? Qt.vector3d(root.led.r*.45,root.led.g*.45,root.led.b*.45) : Qt.vector3d(0,0,0)
                        }
                    }
                }
            }
            RuntimeLoader {
                id: loader
                source: root.modelFile
                visible: !root.genericModel && status===RuntimeLoader.Success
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
        let a=points[idx]
        let p=turn.sceneTransform.times(Qt.vector3d(a[0],a[1],a[2]))
        let f=height/(2*Math.tan(35*Math.PI/360)*(zoomSmooth-p.z))
        return Qt.point(width/2+p.x*f,height/2-p.y*f)
    }
    Repeater {
        model: root.genericModel && root.labels ? root.buttons : 0
        delegate: Item {
            required property int index
            property int number: index+1
            property point pt: root.project(index)
            property bool leftSide: [1,4,5,6].indexOf(number)>=0
            property real targetX: root.width/2+(leftSide?-1:1)*Math.min(154,root.width*.43)
            property real targetY: root.height/2+[-119,-110,-46,12,80,-54,22,89][index]
            property bool active: root.selected===number || root.hovered===number || root.physical===number
            x: targetX; y: targetY
            Rectangle {
                width: Math.hypot(pt.x-targetX,pt.y-targetY); height: 1
                transformOrigin: Item.Left
                rotation: Math.atan2(pt.y-targetY,pt.x-targetX)*180/Math.PI
                color: active ? "#5dde89" : "#8c9aa6"
            }
            Rectangle { x: pt.x-targetX-3; y: pt.y-targetY-3; width: 6; height: 6; radius: 3; color: active?"#5dde89":"#364652"; border.color:"white" }
            Rectangle {
                x:-14; y:-14; width:28; height:28; radius:14
                scale: root.physical===number ? 1.32 : 1
                Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }
                color: root.physical===number ? "#ffb448" : active ? "#5dde89" : "#27313b"
                border.color: active ? "#5dde89" : "#a8b9c3"
                Text { anchors.centerIn: parent; text: ("0"+number).slice(-2); color: active ? "#101b19" : "white"; font.pixelSize: 12 }
                MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onEntered: root.hovered=number
                    onExited: root.hovered=0
                    onClicked: root.clickButton(number)
                }
            }
        }
    }
}
