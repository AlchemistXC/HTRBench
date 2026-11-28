function [mapping,accepted] = mapLoggerColumns(parent,data,suggested)
%MAPLOGGERCOLUMNS Preview a logger table and confirm columns and units.
if nargin < 3 || isempty(suggested)
    suggested = io.suggestLoggerColumns(data);
end
mapping = suggested;
accepted = false;
parentPosition = parent.Position;
windowWidth = 760;
windowHeight = 540;
position = [parentPosition(1)+(parentPosition(3)-windowWidth)/2, ...
    parentPosition(2)+(parentPosition(4)-windowHeight)/2, ...
    windowWidth,windowHeight];
dialog = uifigure('Name','ロガー CSV の列と単位を確認', ...
    'Position',position,'WindowStyle','modal', ...
    'CloseRequestFcn',@(~,~)cancel());
cleanup = onCleanup(@()closeDialog(dialog));
layout = uigridlayout(dialog,[9,3]);
layout.ColumnWidth = {150,'1x',105};
layout.RowHeight = {32,32,32,32,32,32,32,'1x',38};
layout.Padding = [12,10,12,10];
layout.RowSpacing = 5;
intro = uilabel(layout,'Text', ...
    '先頭 5 行を確認し、列名と元データの単位を指定してください。');
intro.Layout.Row = 1;
intro.Layout.Column = [1,3];
fields = {'time','voltage','current','wireTemp', ...
    'copperTemp','ambientTemp'};
titles = {'時間','電圧','電流','発熱線温度','銅板温度','周囲温度'};
unitChoices = {{'s','ms'},{'V','mV'},{'A','mA'}, ...
    {'C','K'},{'C','K'},{'C','K'}};
names = string(data.Properties.VariableNames);
choices = ["(なし)",names];
selectors = struct();
units = struct();
for k = 1:numel(fields)
    row = k+1;
    label = uilabel(layout,'Text',titles{k});
    label.Layout.Row = row;
    label.Layout.Column = 1;
    selectors.(fields{k}) = uidropdown(layout, ...
        'Items',cellstr(choices),'ItemsData',["",names]);
    selectors.(fields{k}).Layout.Row = row;
    selectors.(fields{k}).Layout.Column = 2;
    selectors.(fields{k}).Value = suggested.(fields{k});
    units.(fields{k}) = uidropdown(layout,'Items',unitChoices{k});
    units.(fields{k}).Layout.Row = row;
    units.(fields{k}).Layout.Column = 3;
    units.(fields{k}).Value = char(suggested.units.(fields{k}));
end
preview = uitable(layout,'Data',data(1:min(5,height(data)),:));
preview.Layout.Row = 8;
preview.Layout.Column = [1,3];
buttons = uigridlayout(layout,[1,2]);
buttons.Layout.Row = 9;
buttons.Layout.Column = [2,3];
buttons.ColumnWidth = {'1x','1x'};
buttons.Padding = [0,0,0,0];
uibutton(buttons,'Text','キャンセル', ...
    'ButtonPushedFcn',@(~,~)cancel());
uibutton(buttons,'Text','この設定で読み込む', ...
    'BackgroundColor',[0.12,0.43,0.68], ...
    'FontColor',[1,1,1], ...
    'ButtonPushedFcn',@(~,~)accept());
uiwait(dialog);

    function accept()
        candidate = struct();
        candidate.units = struct();
        for index = 1:numel(fields)
            field = fields{index};
            candidate.(field) = string(selectors.(field).Value);
            candidate.units.(field) = string(units.(field).Value);
        end
        try
            io.importLoggerCSV(data,candidate);
        catch exception
            uialert(dialog,ui.localizeError(exception),'列と単位を確認');
            return;
        end
        mapping = candidate;
        accepted = true;
        uiresume(dialog);
    end

    function cancel()
        accepted = false;
        uiresume(dialog);
    end
end

function closeDialog(dialog)
if isvalid(dialog), delete(dialog); end
end
