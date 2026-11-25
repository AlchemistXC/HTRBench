function [wireGraph, branchR20Ohm, accepted] = editBranches(parent, wireGraph, branchR20Ohm)
%EDITBRANCHES Edit per-edge branch and cold-lead assignments in a modal UI.
accepted = false;
dialog = uifigure('Name','配線分岐と非発熱リード線', ...
    'Position',[200,200,600,500],'WindowStyle','modal', ...
    'CloseRequestFcn',@(~,~)cancel());
parentPosition = parent.Position;
dialogPosition = dialog.Position;
dialogPosition(1:2) = parentPosition(1:2) + ...
    (parentPosition(3:4)-dialogPosition(3:4))/2;
dialog.Position = dialogPosition;
layout = uigridlayout(dialog,[4,1]);
layout.RowHeight = {48,'1x',42,42};
label = uilabel(layout,'Text', ...
    '各辺に正の分岐 ID を指定します。非発熱リード線は発熱線のチェックを外してください。', ...
    'WordWrap','on');
label.Layout.Row = 1;
edges = wireGraph.edges;
edgeTable = table(double([edges.edgeID])',double([edges.lengthMM])', ...
    double([edges.branchID])',logical([edges.isHeating])', ...
    'VariableNames',{'Edge','Length_mm','BranchID','isHeating'});
editor = uitable(layout,'Data',edgeTable, ...
    'ColumnEditable',[false,false,true,true]);
editor.ColumnName = {'辺 ID','線長 (mm)','分岐 ID','発熱線'};
editor.Layout.Row = 2;
row = uigridlayout(layout,[1,2]);
row.Layout.Row = 3;
row.ColumnWidth = {240,'1x'};
uilabel(row,'Text','分岐 R20 (Ω)、ID 昇順:');
if isempty(branchR20Ohm)
    initial = '';
else
    initial = char(strjoin(compose('%.6g',branchR20Ohm),', '));
end
resistanceField = uieditfield(row,'text','Value',initial);
resistanceField.Layout.Column = 2;
buttons = uigridlayout(layout,[1,2]);
buttons.Layout.Row = 4;
buttons.ColumnWidth = {'1x','1x'};
buttons.Padding = [0,0,0,0];
uibutton(buttons,'Text','適用', ...
    'ButtonPushedFcn',@(~,~)applyChanges());
uibutton(buttons,'Text','キャンセル', ...
    'ButtonPushedFcn',@(~,~)cancel());
uiwait(dialog);
if isvalid(dialog), delete(dialog); end
    function applyChanges()
        try
            values = editor.Data;
            IDs = values.BranchID;
            if any(~isfinite(IDs)) || any(IDs < 1) || any(IDs ~= round(IDs))
                error('HTRBench:InvalidCircuit', ...
                    '分岐 ID は正の整数で指定してください。');
            end
            revisedEdges = edges;
            for index = 1:numel(revisedEdges)
                revisedEdges(index).branchID = int32(IDs(index));
                revisedEdges(index).isHeating = logical(values.isHeating(index));
            end
            revisedGraph = model.WireGraph(revisedEdges, ...
                wireGraph.endpointCount,wireGraph.branchpointCount, ...
                wireGraph.disconnectedComponentCount);
            cleaned = regexprep(resistanceField.Value,'[\[\],;]',' ');
            if isempty(strtrim(cleaned))
                revisedR = [];
            else
                revisedR = sscanf(cleaned,'%f')';
                heatingIDs = unique([revisedEdges([revisedEdges.isHeating]).branchID]);
                if numel(revisedR) ~= numel(heatingIDs) || ...
                        any(~isfinite(revisedR)) || any(revisedR <= 0)
                    error('HTRBench:InvalidCircuit', ...
                        '発熱する各分岐に正の R20 値を 1 つずつ入力してください。');
                end
            end
            wireGraph = revisedGraph;
            branchR20Ohm = revisedR;
            accepted = true;
            uiresume(dialog);
        catch exception
            uialert(dialog,exception.message,'分岐設定のエラー');
        end
    end
    function cancel()
        accepted = false;
        uiresume(dialog);
    end
end
