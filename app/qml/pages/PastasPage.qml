import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

C.Page {
    id: page
    padding: Theme.pageMargin
    background: null
    property var categories: []
    property int expandedId: 0
    property int pendingDeleteCategory: 0
    property int pendingDeleteOption: 0
    function reload() {
        categories = Pastas.categories()
        var found=false
        for(var i=0;i<categories.length;i++) if(categories[i].id===expandedId) found=true
        if(!found) expandedId=categories.length?categories[0].id:0
    }
    function locked(){ Bridge.notify("Edición bloqueada","Desbloquea la edición desde el menú de usuario.","warning") }
    function report(r){ Bridge.notify(r.ok?"Guardado":"Error",r.message||"",r.ok?"success":"error"); if(r.ok)reload() }
    function addCategory(){
        if(!Security.unlocked){locked();return}
        var n=newCategoryField.text.trim(); if(!n)return
        var r=Pastas.save_category({id:0,name:n,selection_mode:"multiple",required:false,sort:categories.length*10,active:true})
        if(r.ok){newCategoryField.text="";expandedId=r.id} report(r)
    }
    function saveCategory(id,name,mode,required,sort,active){
        if(!Security.unlocked){locked();return}
        report(Pastas.save_category({id:id,name:name,selection_mode:mode,required:required,sort:sort,active:active}))
    }
    function addOption(cid,name,price,sort){
        if(!Security.unlocked){locked();return}
        report(Pastas.save_option({id:0,category_id:cid,name:name,price:Number(price||0),available:true,sort:sort}))
    }
    function saveOption(cid,oid,name,price,sort,available){
        if(!Security.unlocked){locked();return}
        report(Pastas.save_option({id:oid,category_id:cid,name:name,price:Number(price||0),available:available,sort:sort}))
    }
    function deleteCategory(id){if(!Security.unlocked){locked();return} pendingDeleteCategory=id;deleteCategoryDialog.open()}
    function deleteOption(id){if(!Security.unlocked){locked();return} pendingDeleteOption=id;deleteOptionDialog.open()}
    Component.onCompleted: reload()
    Connections{target:Pastas;function onDataChanged(){page.reload()}}
    ColumnLayout{
        anchors.fill:parent;spacing:14
        SectionHeader{
            Layout.fillWidth:true;title:"Pastas"
            subtitle:"Administra categorías y opciones que aparecerán al preparar una pasta."
            AppButton{variant:"secondary";iconName:"refresh-cw";text:"Actualizar";onClicked:page.reload()}
        }
        Rectangle{
            Layout.fillWidth:true;Layout.preferredHeight:76;radius:Theme.cardRadius
            color:T.surface;border.width:1;border.color:T.border
            RowLayout{
                anchors.fill:parent;anchors.margins:12;spacing:10
                Text{Layout.fillWidth:true;text:"Nueva categoría";font.pixelSize:Theme.fontBody;font.weight:Font.DemiBold;color:T.text}
                C.TextField{id:newCategoryField;Layout.preferredWidth:260;placeholderText:"Ej. Quesos, Toppings…";color:T.text
                    background:Rectangle{radius:8;color:T.fieldBg;border.color:T.border;border.width:1}
                    onAccepted:page.addCategory()}
                AppButton{variant:"primary";iconName:"plus";text:"Agregar";onClicked:page.addCategory()}
            }
        }
        C.ScrollView{
            Layout.fillWidth:true;Layout.fillHeight:true;clip:true;contentWidth:availableWidth
            ColumnLayout{
                width:parent.width;spacing:10
                Repeater{
                    model:page.categories
                    delegate:Rectangle{
                        id:catCard;required property var modelData
                        Layout.fillWidth:true;radius:11;color:T.surface;border.width:1;border.color:T.border
                        property bool expanded:page.expandedId===modelData.id
                        ColumnLayout{
                            anchors.fill:parent;anchors.margins:12;spacing:9
                            RowLayout{
                                Layout.fillWidth:true;spacing:9
                                Rectangle{Layout.preferredWidth:34;Layout.preferredHeight:34;radius:9;color:T.selected
                                    Icon{anchors.centerIn:parent;name:"folder";size:18;color:T.accent}}
                                ColumnLayout{Layout.fillWidth:true;spacing:1
                                    Text{text:catCard.modelData.name;font.pixelSize:Theme.fontSubtitle;font.weight:Font.DemiBold;color:T.text}
                                    Text{text:catCard.modelData.option_count+" opciones · "+(catCard.modelData.selection_mode==="single"?"una selección":"varias selecciones")+(catCard.modelData.required?" · obligatoria":" · opcional");font.pixelSize:Theme.fontSmall;color:T.textSec}
                                }
                                AppButton{variant:"secondary";iconName:catCard.expanded?"chevron-up":"chevron-down";text:catCard.expanded?"Contraer":"Desplegar"
                                    onClicked:page.expandedId=catCard.expanded?0:catCard.modelData.id}
                                AppButton{variant:"danger";iconName:"trash-2";text:"Eliminar";onClicked:page.deleteCategory(catCard.modelData.id)}
                            }
                            ColumnLayout{
                                visible:catCard.expanded;Layout.fillWidth:true;spacing:8
                                Rectangle{Layout.fillWidth:true;height:1;color:T.border}
                                RowLayout{
                                    Layout.fillWidth:true
                                    C.TextField{id:catName;Layout.fillWidth:true;text:catCard.modelData.name;color:T.text
                                        background:Rectangle{radius:7;color:T.fieldBg;border.color:T.border;border.width:1}}
                                    C.ComboBox{id:catMode;Layout.preferredWidth:175;model:["Una selección","Varias selecciones"]
                                        currentIndex:catCard.modelData.selection_mode==="single"?0:1}
                                    C.CheckBox{id:catRequired;text:"Obligatoria";checked:catCard.modelData.required}
                                    AppButton{variant:"secondary";iconName:"save";text:"Guardar"
                                        onClicked:page.saveCategory(catCard.modelData.id,catName.text,catMode.currentIndex===0?"single":"multiple",
                                            catRequired.checked,catCard.modelData.sort,catCard.modelData.active)}
                                }
                                Text{text:"Opciones";font.pixelSize:Theme.fontBody;font.weight:Font.DemiBold;color:T.text}
                                Repeater{
                                    model:catCard.modelData.options
                                    delegate:Rectangle{
                                        required property var modelData
                                        Layout.fillWidth:true;Layout.preferredHeight:50;radius:8;color:T.subtle;border.width:1;border.color:T.border
                                        RowLayout{
                                            anchors.fill:parent;anchors.margins:6;spacing:6
                                            C.TextField{id:optName;Layout.fillWidth:true;text:modelData.name;color:T.text
                                                background:Rectangle{radius:7;color:T.fieldBg;border.color:T.border;border.width:1}}
                                            C.TextField{id:optPrice;Layout.preferredWidth:95;text:Number(modelData.price).toFixed(2)
                                                validator: DoubleValidator { bottom: 0; decimals: 2 }
                                                inputMethodHints: Qt.ImhFormattedNumbersOnly
                                                color: T.text
                                                background:Rectangle{radius:7;color:T.fieldBg;border.color:T.border;border.width:1}}
                                            C.CheckBox{id:optAvailable;text:"Disponible";checked:modelData.available}
                                            AppButton{variant:"secondary";iconName:"save";text:"Guardar"
                                                onClicked:page.saveOption(catCard.modelData.id,modelData.id,optName.text,optPrice.text,modelData.sort,optAvailable.checked)}
                                            AppButton{variant:"danger";iconName:"trash-2";text:"Quitar";onClicked:page.deleteOption(modelData.id)}
                                        }
                                    }
                                }
                                RowLayout{
                                    Layout.fillWidth:true
                                    C.TextField{id:newOptName;Layout.fillWidth:true;placeholderText:"Nueva opción";color:T.text
                                        background:Rectangle{radius:7;color:T.fieldBg;border.color:T.border;border.width:1}
                                        onAccepted:page.addOption(catCard.modelData.id,text,newOptPrice.text,catCard.modelData.options.length*10)}
                                    C.TextField{id:newOptPrice;Layout.preferredWidth:95;text:"0";placeholderText:"Precio extra"
                                        validator: DoubleValidator { bottom: 0; decimals: 2 }
                                                inputMethodHints: Qt.ImhFormattedNumbersOnly
                                                color: T.text
                                        background:Rectangle{radius:7;color:T.fieldBg;border.color:T.border;border.width:1}}
                                    AppButton{variant:"primary";iconName:"plus";text:"Agregar opción"
                                        onClicked:page.addOption(catCard.modelData.id,newOptName.text,newOptPrice.text,catCard.modelData.options.length*10)}
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    C.Dialog{id:deleteCategoryDialog;modal:true;title:"Eliminar categoría";standardButtons:C.Dialog.Yes|C.Dialog.No
        onAccepted:page.report(Pastas.delete_category(page.pendingDeleteCategory))
        contentItem:C.Label{text:"Se eliminarán sus opciones. Las ventas anteriores conservarán su descripción.";color:T.text;wrapMode:Text.WordWrap;padding:16}}
    C.Dialog{id:deleteOptionDialog;modal:true;title:"Eliminar opción";standardButtons:C.Dialog.Yes|C.Dialog.No
        onAccepted:page.report(Pastas.delete_option(page.pendingDeleteOption))
        contentItem:C.Label{text:"La opción ya no aparecerá en nuevas pastas. Las ventas anteriores no cambian.";color:T.text;wrapMode:Text.WordWrap;padding:16}}
}
