import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

C.Dialog{
    id:dlg;modal:true;anchors.centerIn:C.Overlay.overlay
    width:Math.min(660,parent?parent.width-30:660);height:Math.min(740,parent?parent.height-30:740)
    padding:18;title:"Personaliza tu pasta";standardButtons:C.Dialog.NoButton
    property int productId:0
    property var productData:({})
    property var categories:[]
    property var selected:({})
    property int expandedId:0
    property string errorText:""
    function openFor(pid){
        var r=Pos.pasta_options(pid)
        if(!r.ok){Bridge.notify("No disponible",r.message||"No se pudo cargar el menú.","warning");return}
        productId=pid;productData=r.product||{};categories=r.categories||[];selected=({})
        expandedId=categories.length?categories[0].id:0;errorText="";noteField.text="";open()
    }
    function count(c){var n=0;var a=c.options||[];for(var i=0;i<a.length;i++)if(selected[a[i].id])n++;return n}
    function toggle(c,id){
        var next=({});for(var k in selected)next[k]=true
        if(c.selection_mode==="single"){var a=c.options||[];for(var i=0;i<a.length;i++)delete next[a[i].id];next[id]=true}
        else if(next[id])delete next[id];else next[id]=true
        selected=next;errorText=""
    }
    readonly property real extras:{
        var n=0;for(var i=0;i<categories.length;i++){var a=categories[i].options||[]
        for(var j=0;j<a.length;j++)if(selected[a[j].id])n+=Number(a[j].price||0)}
        return Math.round(n*100)/100
    }
    readonly property real total:Number(productData.price||0)+extras
    readonly property bool valid:{
        for(var i=0;i<categories.length;i++){var c=categories[i];var n=count(c)
        if(c.required&&n===0)return false;if(c.selection_mode==="single"&&n>1)return false}
        return true
    }
    function confirmAdd(){
        var ids=[];for(var k in selected)if(selected[k])ids.push(Number(k))
        var r=Pos.add_to_cart_with_pasta(productId,ids,noteField.text.trim())
        if(r.ok)close();else errorText=r.message||"Revisa tu selección."
    }
    contentItem:ColumnLayout{
        spacing:10
        RowLayout{
            Layout.fillWidth:true;spacing:10
            ProductThumbnail{Layout.preferredWidth:62;Layout.preferredHeight:62;source:dlg.productData.image||""}
            ColumnLayout{Layout.fillWidth:true;spacing:2
                Text{text:dlg.productData.name||"Pasta";font.pixelSize:Theme.fontSubtitle;font.weight:Font.DemiBold;color:T.text}
                Text{text:"Precio base: "+Bridge.money(Number(dlg.productData.price||0));font.pixelSize:Theme.fontSmall;color:T.textSec}
                Text{text:"Despliega las categorías para ver sus opciones.";font.pixelSize:Theme.fontSmall;color:T.textSec}
            }
        }
        Rectangle{Layout.fillWidth:true;height:1;color:T.border}
        C.ScrollView{
            Layout.fillWidth:true;Layout.fillHeight:true;clip:true;contentWidth:availableWidth
            ColumnLayout{
                width:parent.width;spacing:8
                Repeater{
                    model:dlg.categories
                    delegate:Rectangle{
                        id:cat;required property var modelData
                        Layout.fillWidth:true;radius:9;color:T.surface;border.width:1;border.color:T.border
                        property bool expanded:dlg.expandedId===modelData.id
                        ColumnLayout{
                            anchors.fill:parent;anchors.margins:9;spacing:7
                            RowLayout{
                                Layout.fillWidth:true;spacing:8
                                Icon{name:"folder";size:18;color:T.accent}
                                ColumnLayout{Layout.fillWidth:true;spacing:1
                                    Text{text:cat.modelData.name;font.pixelSize:Theme.fontBody;font.weight:Font.DemiBold;color:T.text}
                                    Text{text:cat.modelData.required?"Obligatoria": "Opcional";font.pixelSize:Theme.fontSmall;color:T.textSec}}
                                StatusBadge{kind:dlg.count(cat.modelData)>0?"success":"neutral";text:dlg.count(cat.modelData)+" elegida(s)"}
                                Icon{name:cat.expanded?"chevron-up":"chevron-down";size:17;color:T.textSec}
                                MouseArea{anchors.fill:parent;cursorShape:Qt.PointingHandCursor
                                    onClicked:dlg.expandedId=cat.expanded?0:cat.modelData.id}
                            }
                            ColumnLayout{
                                visible:cat.expanded;Layout.fillWidth:true;spacing:5
                                Repeater{
                                    model:cat.modelData.options
                                    delegate:Rectangle{
                                        id:opt;required property var modelData
                                        Layout.fillWidth:true;Layout.preferredHeight:43;radius:8
                                        property bool chosen:!!dlg.selected[modelData.id]
                                        color:chosen?T.selected:mouse.containsMouse?T.hover:T.subtle
                                        border.width:chosen?2:1;border.color:chosen?T.accent:T.border
                                        RowLayout{
                                            anchors.fill:parent;anchors.leftMargin:9;anchors.rightMargin:9;spacing:8
                                            Icon{name:opt.chosen?"check-circle-2":"circle";size:17;color:opt.chosen?T.accent:T.textMuted}
                                            Text{Layout.fillWidth:true;text:modelData.name;font.pixelSize:Theme.fontBody
                                                font.weight:opt.chosen?Font.DemiBold:Font.Normal;color:T.text}
                                            Text{visible:Number(modelData.price||0)>0;text:"+"+Bridge.money(Number(modelData.price||0))
                                                font.pixelSize:Theme.fontSmall;color:T.textSec}
                                        }
                                        MouseArea{id:mouse;anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                                            onClicked:dlg.toggle(cat.modelData,modelData.id)}
                                    }
                                }
                                EmptyState{visible:cat.modelData.options.length===0;Layout.fillWidth:true
                                    iconName:"list-x";title:"Sin opciones";detail:"Agrega opciones en el módulo Pastas."}
                            }
                        }
                    }
                }
            }
        }
        C.TextField{id:noteField;Layout.fillWidth:true;placeholderText:"Nota para cocina (opcional)";color:T.text
            background:Rectangle{radius:8;color:T.fieldBg;border.color:T.border;border.width:1}}
        Text{Layout.fillWidth:true;visible:dlg.errorText.length>0;text:dlg.errorText;color:T.danger
            font.pixelSize:Theme.fontSmall;wrapMode:Text.WordWrap}
        Rectangle{Layout.fillWidth:true;height:1;color:T.border}
        RowLayout{
            Layout.fillWidth:true
            ColumnLayout{spacing:1;Text{text:"Total";font.pixelSize:Theme.fontSmall;color:T.textSec}
                Text{text:Bridge.money(dlg.total);font.pixelSize:Theme.fontSubtitle;font.weight:Font.Bold;color:T.text}}
            Item{Layout.fillWidth:true}
            AppButton{variant:"secondary";text:"Cancelar";onClicked:dlg.close()}
            AppButton{variant:"primary";iconName:"check";text:"Agregar al ticket";enabled:dlg.valid;onClicked:dlg.confirmAdd()}
        }
    }
}
