classdef TabExtraction < handle
    % Classical/ONNX segmentation and in-place brush correction.
    properties
        App
        Tab
        Axes
        Channel
        Sensitivity
        Thickness
        StructureSensitivity
        Flatfield
        BrushRadius
        BrushMode
        UndoStack = {}
        RedoStack = {}
        StateItemID = ""
        IsDrawing = false
        Stroke = zeros(0,2)
        ActiveBrushMode = "AddWire"
        CursorHandle
    end
    methods
        function view = TabExtraction(app,parent)
            view.App = app;
            view.Tab = uitab(parent,'Title','2  配線抽出');
            layout = uigridlayout(view.Tab,[1,2]);
            layout.ColumnWidth = {'3x',310};
            view.Axes = uiaxes(layout);
            view.Axes.Layout.Column = 1;
            title(view.Axes,'正射画像と補正済み発熱線マスク');
            controls = uigridlayout(layout,[15,2]);
            controls.Layout.Column = 2;
            controls.ColumnWidth = {130,'1x'};
            controls.RowHeight = {30,34,34,34,34,30,30, ...
                34,34,34,34,34,34,60,'1x'};
            view.label(controls,1,'色チャネル');
            view.Channel = uidropdown(controls, ...
                'Items',{'グレースケール','赤 (R)','緑 (G)','青 (B)', ...
                '明度 (L)','Lab a','Lab b'}, ...
                'ItemsData',{'gray','R','G','B','L','a','b'}, ...
                'Value','gray','ValueChangedFcn',@(~,~)app.guarded(@()view.runClassical()));
            view.Channel.Layout.Row = 1;
            view.Channel.Layout.Column = 2;
            view.label(controls,2,'線幅 (px)');
            view.Thickness = uislider(controls,'Limits',[2,12],'Value',5, ...
                'MajorTicks',[2,5,8,12], ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.runClassical()));
            view.Thickness.Layout.Row = 2;
            view.Thickness.Layout.Column = 2;
            view.label(controls,3,'ヘッセ感度');
            view.StructureSensitivity = uislider(controls, ...
                'Limits',[0.2,3],'Value',1,'MajorTicks',[0.2,1,2,3], ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.runClassical()));
            view.StructureSensitivity.Layout.Row = 3;
            view.StructureSensitivity.Layout.Column = 2;
            view.label(controls,4,'しきい値');
            view.Sensitivity = uislider(controls,'Limits',[0.2,0.9],'Value',0.55, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.runClassical()));
            view.Sensitivity.MajorTicks = [0.2,0.55,0.9];
            view.Sensitivity.Layout.Row = 4;
            view.Sensitivity.Layout.Column = 2;
            view.label(controls,5,'ブラシ半径 (px)');
            view.BrushRadius = uislider(controls,'Limits',[1,30],'Value',4);
            view.BrushRadius.MajorTicks = [1,10,20,30];
            view.BrushRadius.Layout.Row = 5;
            view.BrushRadius.Layout.Column = 2;
            view.label(controls,6,'ブラシ操作');
            view.BrushMode = uidropdown(controls,'Items', ...
                {'線を追加','線を消去','非発熱部を指定', ...
                '非発熱指定を解除','移動・拡大'}, ...
                'ItemsData',{'AddWire','EraseWire','MarkNonHeating', ...
                'EraseNonHeating','PanZoom'}, ...
                'Value','AddWire');
            view.BrushMode.Layout.Row = 6;
            view.BrushMode.Layout.Column = 2;
            view.Flatfield = uicheckbox(controls,'Text','照明むらを補正', ...
                'Value',false, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.runClassical()));
            view.Flatfield.Layout.Row = 7;
            view.Flatfield.Layout.Column = [1,2];
            view.button(controls,8,'Frangi 抽出を実行',@()view.runClassical());
            view.button(controls,9,'ローカル ONNX を読み込む',@()view.runONNX());
            view.button(controls,10,'配線トポロジーを作成',@()view.buildGraph());
            view.button(controls,11,'元に戻す',@()view.undo());
            view.button(controls,12,'やり直す',@()view.redo());
            view.button(controls,13,'学習用パッチを出力',@()view.exportPatches());
            helpLabel = uilabel(controls,'Text', ...
                '左ドラッグで描画、右ドラッグで消去。ホイールで拡大、Ctrl+Z/Y で戻す・やり直す。', ...
                'WordWrap','on');
            helpLabel.Layout.Row = 14;
            helpLabel.Layout.Column = [1,2];
        end
        function refresh(view)
            item = view.App.currentItem();
            cla(view.Axes);
            if isempty(item) || isempty(item.rectifiedImage)
                title(view.Axes,'写真を透視補正するか、デモを読み込んでください');
                return;
            end
            displayImage = im2double(item.rectifiedImage);
            if size(displayImage,3) == 1
                displayImage = repmat(displayImage,1,1,3);
            end
            if ~view.App.LayerImage.Value
                displayImage(:) = 0.15;
            end
            if view.App.LayerMask.Value && ~isempty(item.wireMask)
                mask = logical(item.wireMask);
                if ~isempty(item.nonHeatingMask)
                    cold = logical(item.nonHeatingMask);
                else
                    cold = false(size(mask));
                end
                hot = mask & ~cold;
                displayImage(:,:,1) = max(displayImage(:,:,1),0.9*double(hot));
                displayImage(:,:,2) = displayImage(:,:,2).*(1-0.55*double(hot));
                displayImage(:,:,3) = displayImage(:,:,3).*(1-0.55*double(hot));
                if view.App.LayerCold.Value
                    for channel = 1:3
                        plane = displayImage(:,:,channel);
                        plane(cold) = 0.55;
                        displayImage(:,:,channel) = plane;
                    end
                end
            end
            handle = image(view.Axes,displayImage);
            handle.ButtonDownFcn = @(~,~)view.App.guarded(@()view.beginStroke());
            axis(view.Axes,'image');
            view.Axes.YDir = 'reverse';
            title(view.Axes,'ブラシ修正: 赤 = 発熱線、灰 = 非発熱リード線');
            hold(view.Axes,'on');
            if view.App.LayerWire.Value
                for k = 1:numel(item.wireGraph.edges)
                    if ~item.wireGraph.edges(k).isHeating && ...
                            ~view.App.LayerCold.Value, continue; end
                    pts = vision.physicalMMToPx(item.wireGraph.edges(k).ptsMM, ...
                        item.calibration);
                    if item.wireGraph.edges(k).isHeating
                        color = [0,0.82,0.94];
                    else
                        color = [0.5,0.5,0.5];
                    end
                    lineHandle = plot(view.Axes,pts(:,1),pts(:,2), ...
                        'Color',color,'LineWidth',1);
                    lineHandle.HitTest = 'off';
                end
            end
            if view.App.LayerEndpoints.Value
                ui.drawWireNodes(view.Axes,item.wireGraph,item.calibration);
            end
            if view.App.LayerDatum.Value
                ui.drawDatumAxes(view.Axes,item.calibration);
            end
            ui.drawScaleBar(view.Axes,item.calibration);
            view.CursorHandle = plot(view.Axes,nan,nan,'--', ...
                'Color',[0,0.85,1],'LineWidth',1,'HitTest','off');
            hold(view.Axes,'off');
        end
        function runClassical(view)
            item = view.requireRectified();
            view.pushUndo(item);
            [item.wireMask,~] = view.App.runBusy('発熱線を抽出しています', ...
                @()vision.extractWireClassical(item.rectifiedImage, ...
                'channel',string(view.Channel.Value), ...
                'thicknessPxRange',2:round(view.Thickness.Value), ...
                'structureSensitivity',view.StructureSensitivity.Value, ...
                'binSensitivity',view.Sensitivity.Value, ...
                'flatfield',view.Flatfield.Value, ...
                'padMask',item.padMask));
            if isempty(item.nonHeatingMask)
                item.nonHeatingMask = false(size(item.wireMask));
            end
            item.wireGraph = model.WireGraph();
            item.wireGraphDirty = true;
            view.App.refreshAll();
        end
        function runONNX(view)
            item = view.requireRectified();
            [name,folder] = uigetfile('*.onnx','ローカル分割モデルを選択');
            if isequal(name,0), return; end
            view.pushUndo(item);
            [item.wireMask,~] = view.App.runBusy('ONNX 分割を実行しています', ...
                @()vision.extractWireONNX(item.rectifiedImage,fullfile(folder,name)));
            if isempty(item.nonHeatingMask)
                item.nonHeatingMask = false(size(item.wireMask));
            end
            item.wireGraph = model.WireGraph();
            item.wireGraphDirty = true;
            view.App.refreshAll();
        end
        function buildGraph(view)
            item = view.requireRectified();
            if isempty(item.wireMask)
                error('HTRBench:MissingMask', ...
                    '先に発熱線マスクを抽出または描画してください。');
            end
            item.wireGraphDirty = true;
            view.App.runBusy('配線トポロジーを解析しています', ...
                @()item.rebuildTopology());
            view.App.refreshAll();
        end
        function beginStroke(view)
            if string(view.BrushMode.Value) == "PanZoom", return; end
            view.ActiveBrushMode = string(view.BrushMode.Value);
            if strcmp(view.App.Figure.SelectionType,'alt')
                if view.ActiveBrushMode == "MarkNonHeating" || ...
                        view.ActiveBrushMode == "EraseNonHeating"
                    view.ActiveBrushMode = "EraseNonHeating";
                else
                    view.ActiveBrushMode = "EraseWire";
                end
            end
            item = view.requireRectified();
            if isempty(item.wireMask)
                item.wireMask = false(size(item.rectifiedImage,1), ...
                    size(item.rectifiedImage,2));
                item.nonHeatingMask = false(size(item.wireMask));
            end
            view.pushUndo(item);
            view.IsDrawing = true;
            view.Stroke = view.currentPoint();
            view.App.Figure.WindowButtonMotionFcn = @(~,~)view.App.guarded(@()view.extendStroke());
            view.App.Figure.WindowButtonUpFcn = @(~,~)view.App.guarded(@()view.finishStroke());
        end
        function extendStroke(view)
            if view.IsDrawing
                view.Stroke(end+1,:) = view.currentPoint();
            end
            view.updateCursor();
        end
        function finishStroke(view)
            view.App.Figure.WindowButtonMotionFcn = ...
                @(~,~)view.App.guarded(@()view.App.mouseMoved());
            view.App.Figure.WindowButtonUpFcn = [];
            if ~view.IsDrawing, return; end
            view.IsDrawing = false;
            item = view.App.currentItem();
            view.Stroke(end+1,:) = view.currentPoint();
            [item.wireMask,item.nonHeatingMask] = vision.editMaskBrush( ...
                item.wireMask,item.nonHeatingMask,view.Stroke, ...
                view.BrushRadius.Value,view.ActiveBrushMode);
            item.wireGraph = model.WireGraph();
            item.wireGraphDirty = true;
            view.App.refreshAll();
        end
        function undo(view)
            if isempty(view.UndoStack), return; end
            item = view.App.currentItem();
            if isempty(item) || item.id ~= view.StateItemID
                view.UndoStack = {};
                view.RedoStack = {};
                return;
            end
            view.RedoStack{end+1} = view.snapshot(item);
            previous = view.UndoStack{end};
            view.UndoStack(end) = [];
            item.wireMask = previous.wireMask;
            item.nonHeatingMask = previous.nonHeatingMask;
            item.wireGraph = model.WireGraph();
            item.wireGraphDirty = true;
            view.App.refreshAll();
        end
        function redo(view)
            if isempty(view.RedoStack), return; end
            item = view.App.currentItem();
            if isempty(item) || item.id ~= view.StateItemID
                view.UndoStack = {};
                view.RedoStack = {};
                return;
            end
            view.UndoStack{end+1} = view.snapshot(item);
            next = view.RedoStack{end};
            view.RedoStack(end) = [];
            item.wireMask = next.wireMask;
            item.nonHeatingMask = next.nonHeatingMask;
            item.wireGraph = model.WireGraph();
            item.wireGraphDirty = true;
            view.App.refreshAll();
        end
        function exportPatches(view,folder)
            item = view.requireRectified();
            if nargin < 2
                folder = uigetdir(pwd,'学習用パッチの保存先を選択');
                if isequal(folder,0), return; end
            end
            view.App.runBusy('学習用パッチを出力しています', ...
                @()io.exportTrainingPatch(item,folder));
        end
        function updateCursor(view)
            if isempty(view.CursorHandle) || ~isvalid(view.CursorHandle)
                return;
            end
            center = view.currentPoint();
            limitsX = view.Axes.XLim;
            limitsY = view.Axes.YLim;
            if any(~isfinite(center)) || center(1) < min(limitsX) || ...
                    center(1) > max(limitsX) || center(2) < min(limitsY) || ...
                    center(2) > max(limitsY)
                view.CursorHandle.XData = nan;
                view.CursorHandle.YData = nan;
                return;
            end
            angles = linspace(0,2*pi,49);
            radius = view.BrushRadius.Value;
            view.CursorHandle.XData = center(1)+radius*cos(angles);
            view.CursorHandle.YData = center(2)+radius*sin(angles);
        end
        function zoomAtCursor(view,scrollCount)
            center = view.currentPoint();
            if any(~isfinite(center)), return; end
            xLimits = view.Axes.XLim;
            yLimits = view.Axes.YLim;
            if center(1) < min(xLimits) || center(1) > max(xLimits) || ...
                    center(2) < min(yLimits) || center(2) > max(yLimits)
                return;
            end
            factor = 1.18^scrollCount;
            view.Axes.XLim = center(1)+(xLimits-center(1))*factor;
            view.Axes.YLim = center(2)+(yLimits-center(2))*factor;
            view.updateCursor();
        end
    end
    methods (Access = private)
        function label(~,layout,row,textValue)
            control = uilabel(layout,'Text',textValue);
            control.Layout.Row = row;
            control.Layout.Column = 1;
        end
        function button(view,layout,row,textValue,callback)
            control = uibutton(layout,'Text',textValue, ...
                'ButtonPushedFcn',@(~,~)view.App.guarded(callback));
            control.Layout.Row = row;
            control.Layout.Column = [1,2];
            if row == 8 || row == 10
                control.BackgroundColor = [0.12,0.43,0.68];
                control.FontColor = [1,1,1];
            end
        end
        function item = requireRectified(view)
            item = view.App.currentItem();
            if isempty(item) || isempty(item.rectifiedImage)
                error('HTRBench:MissingImage', ...
                    '先に HTR 画像を透視補正してください。');
            end
        end
        function pushUndo(view,item)
            if item.id ~= view.StateItemID
                view.UndoStack = {};
                view.RedoStack = {};
                view.StateItemID = item.id;
            end
            view.UndoStack{end+1} = view.snapshot(item);
            if numel(view.UndoStack) > 10
                view.UndoStack(1) = [];
            end
            view.RedoStack = {};
        end
        function state = snapshot(~,item)
            state = struct('wireMask',item.wireMask, ...
                'nonHeatingMask',item.nonHeatingMask);
        end
        function point = currentPoint(view)
            position = view.Axes.CurrentPoint;
            point = position(1,1:2);
        end
    end
end
