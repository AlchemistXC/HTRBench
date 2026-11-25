function [answer, accepted] = promptText(parent, dialogTitle, prompt, initialValue)
%PROMPTTEXT Show a modal text prompt using programmatic uifigure controls.
answer = string(initialValue);
accepted = false;
dialog = uifigure('Name',char(string(dialogTitle)), ...
    'Position',[200,200,430,160],'WindowStyle','modal', ...
    'CloseRequestFcn',@(~,~)cancel());
parentPosition = parent.Position;
dialogPosition = dialog.Position;
dialogPosition(1:2) = parentPosition(1:2) + ...
    (parentPosition(3:4)-dialogPosition(3:4))/2;
dialog.Position = dialogPosition;
layout = uigridlayout(dialog,[3,1]);
layout.RowHeight = {30,'1x',40};
uilabel(layout,'Text',char(string(prompt)));
field = uieditfield(layout,'text','Value',char(answer));
field.Layout.Row = 2;
buttons = uigridlayout(layout,[1,2]);
buttons.Layout.Row = 3;
buttons.ColumnWidth = {'1x','1x'};
buttons.Padding = [0,0,0,0];
uibutton(buttons,'Text','決定','ButtonPushedFcn',@(~,~)accept());
uibutton(buttons,'Text','キャンセル','ButtonPushedFcn',@(~,~)cancel());
uiwait(dialog);
if isvalid(dialog), delete(dialog); end
    function accept()
        answer = string(field.Value);
        accepted = true;
        uiresume(dialog);
    end
    function cancel()
        accepted = false;
        uiresume(dialog);
    end
end
