classdef TabCompare < handle
    % Datum-aligned multi-HTR overlay, normalization and report export.
    properties
        App
        Tab
        OverlayAxes
        CurveAxes
        SummaryTable
        ModeField
        TimeEndField
        CurveModeField
        ReferencePowerField
        BaselineField
        BaselineIndex = 1
    end
    methods
        function view = TabCompare(app,parent)
            view.App = app;
            view.Tab = uitab(parent,'Title','4  比較');
            outer = uigridlayout(view.Tab,[2,1]);
            outer.RowHeight = {'3x','2x'};
            top = uigridlayout(outer,[1,2]);
            top.Layout.Row = 1;
            top.ColumnWidth = {'1x','1x'};
            view.OverlayAxes = uiaxes(top);
            view.OverlayAxes.Layout.Column = 1;
            title(view.OverlayAxes,'物理基準で位置合わせした HTR');
            right = uigridlayout(top,[2,1]);
            right.Layout.Column = 2;
            right.RowHeight = {74,'1x'};
            controls = uigridlayout(right,[2,5]);
            controls.Layout.Row = 1;
            controls.ColumnWidth = {100,'1x',110,90,90};
            controls.RowHeight = {32,32};
            controls.Padding = [0,0,0,0];
            controls.RowSpacing = 4;
            uilabel(controls,'Text','比較条件');
            view.ModeField = uidropdown(controls,'Items', ...
                {'定格 (20°C)','総出力を一致','入力エネルギーを一致'}, ...
                'ItemsData',{'rated_20C','matched_instant_power', ...
                'matched_total_energy'}, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.changeMode()));
            view.ModeField.Layout.Column = 2;
            timeLabel = uilabel(controls,'Text','終了時間 (s)');
            timeLabel.Layout.Column = 3;
            view.TimeEndField = uieditfield(controls,'numeric','Value',300, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.refresh()));
            view.TimeEndField.Layout.Column = 4;
            view.CurveModeField = uidropdown(controls, ...
                'Items',{'P(T)','P(t)'},'Value','P(T)', ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.refresh()));
            view.CurveModeField.Layout.Column = 5;
            refLabel = uilabel(controls,'Text','基準出力 (W)');
            refLabel.Layout.Row = 2;
            refLabel.Layout.Column = 1;
            view.ReferencePowerField = uieditfield(controls,'numeric', ...
                'Value',60,'ValueChangedFcn', ...
                @(~,~)app.guarded(@()view.changeReference()));
            view.ReferencePowerField.Layout.Row = 2;
            view.ReferencePowerField.Layout.Column = 2;
            baselineLabel = uilabel(controls,'Text','基準 HTR');
            baselineLabel.Layout.Row = 2;
            baselineLabel.Layout.Column = 3;
            view.BaselineField = uidropdown(controls, ...
                'Items',{'—'},'ItemsData',1, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.changeBaseline()));
            view.BaselineField.Layout.Row = 2;
            view.BaselineField.Layout.Column = [4,5];
            view.CurveAxes = uiaxes(right);
            view.CurveAxes.Layout.Row = 2;
            title(view.CurveAxes,'P_ROI(T) の比較');
            bottom = uigridlayout(outer,[2,1]);
            bottom.Layout.Row = 2;
            bottom.RowHeight = {38,'1x'};
            actions = uigridlayout(bottom,[1,2]);
            actions.Layout.Row = 1;
            actions.ColumnWidth = {180,'1x'};
            uibutton(actions,'Text','レポート一式を出力', ...
                'ButtonPushedFcn',@(~,~)app.guarded(@()app.exportReport()));
            view.SummaryTable = uitable(bottom);
            view.SummaryTable.Layout.Row = 2;
        end
        function changeMode(view)
            view.App.Project.normalizationMode = string(view.ModeField.Value);
            view.refresh();
        end
        function changeReference(view)
            if view.ReferencePowerField.Value <= 0
                error('HTRBench:InvalidComparison', ...
                    '基準出力には正の値を入力してください。');
            end
            view.App.Project.referencePowerW = view.ReferencePowerField.Value;
            view.refresh();
        end
        function changeBaseline(view)
            view.BaselineIndex = view.BaselineField.Value;
            view.refresh();
        end
        function refresh(view)
            cla(view.OverlayAxes);
            cla(view.CurveAxes);
            view.SummaryTable.Data = table();
            view.ModeField.Value = char(view.App.Project.normalizationMode);
            view.ReferencePowerField.Value = view.App.Project.referencePowerW;
            items = view.App.Project.selectedItems();
            if isempty(items)
                title(view.OverlayAxes,'比較する HTR を選択してください');
                return;
            end
            view.BaselineIndex = min(max(1,view.BaselineIndex),numel(items));
            view.BaselineField.Items = cellstr(string({items.name}));
            view.BaselineField.ItemsData = 1:numel(items);
            view.BaselineField.Value = view.BaselineIndex;
            if any(arrayfun(@(item) isempty(item.wireGraph.edges),items))
                title(view.OverlayAxes, ...
                    '選択した HTR の配線トポロジーを作成してください');
                return;
            end
            mode = view.App.Project.normalizationMode;
            if mode == "matched_total_energy"
                comparison = physics.compareHTRs(view.App.Project,20,mode, ...
                    view.TimeEndField.Value);
            else
                comparison = physics.compareHTRs(view.App.Project,20,mode);
            end
            if view.App.LayerHeat.Value
                firstMap = comparison.metrics{1}.heatMap;
                [xGrid,yGrid] = meshgrid(firstMap.xMM,firstMap.yMM);
                combined = zeros(size(xGrid));
                for k = 1:numel(comparison.metrics)
                    map = comparison.metrics{k}.heatMap;
                    combined = combined+interp2(map.xMM,map.yMM, ...
                        map.P_diffused_cell_W,xGrid,yGrid,'linear',0);
                end
                imagesc(view.OverlayAxes,firstMap.xMM,firstMap.yMM, ...
                    combined/numel(comparison.metrics));
                colormap(view.OverlayAxes,'hot');
                colorbar(view.OverlayAxes);
            end
            hold(view.OverlayAxes,'on');
            for k = 1:numel(items)
                item = items(k);
                for edgeIndex = 1:numel(item.wireGraph.edges)
                    edge = item.wireGraph.edges(edgeIndex);
                    if ~edge.isHeating && ~view.App.LayerCold.Value, continue; end
                    if edge.isHeating
                        edgeColor = item.colorRGB;
                    else
                        edgeColor = [0.5,0.5,0.5];
                    end
                    plot(view.OverlayAxes,edge.ptsMM(:,1),edge.ptsMM(:,2), ...
                        'Color',edgeColor,'LineWidth',1.4);
                end
            end
            if view.App.LayerDatum.Value
                plot(view.OverlayAxes,[-35,35],[0,0], ...
                    'Color',[1,0.7,0.1],'LineWidth',1);
                plot(view.OverlayAxes,[0,0],[-35,35], ...
                    'Color',[0.2,0.8,1],'LineWidth',1);
            end
            if view.App.LayerROI.Value
                polygon = view.roiOutline(view.App.Project.roi);
                plot(view.OverlayAxes,polygon(:,1),polygon(:,2), ...
                    'Color',[1,0.68,0.05],'LineWidth',2);
            end
            hold(view.OverlayAxes,'off');
            axis(view.OverlayAxes,'equal');
            axis(view.OverlayAxes,'padded');
            view.OverlayAxes.YDir = 'normal';
            xlabel(view.OverlayAxes,'X (mm)');
            ylabel(view.OverlayAxes,'Y (mm)');
            title(view.OverlayAxes,'物理基準に合わせた配線');
            hold(view.CurveAxes,'on');
            labels = strings(numel(items),1);
            for k = 1:numel(items)
                if strcmp(view.CurveModeField.Value,'P(t)')
                    series = comparison.timeSeries{k};
                    if ~isempty(series)
                        plot(view.CurveAxes,series.t_s,series.P_ROI_W, ...
                            'Color',items(k).colorRGB,'LineWidth',1.6);
                    end
                else
                    plot(view.CurveAxes,comparison.T_C, ...
                        comparison.P_ROI_T_W(:,k),'Color',items(k).colorRGB, ...
                        'LineWidth',1.6);
                end
                labels(k) = items(k).name;
            end
            hold(view.CurveAxes,'off');
            if strcmp(view.CurveModeField.Value,'P(t)')
                xlabel(view.CurveAxes,'時間 (s)');
            else
                xlabel(view.CurveAxes,'発熱線温度 (°C)');
            end
            ylabel(view.CurveAxes,'P_ROI (W)');
            title(view.CurveAxes,'ROI 内の発生電熱');
            legend(view.CurveAxes,labels,'Location','best');
            [displayData,columnLabels] = ui.formatComparisonTable( ...
                comparison.summary,view.BaselineIndex);
            view.SummaryTable.Data = displayData;
            view.SummaryTable.ColumnName = columnLabels;
        end
    end
    methods (Access = private)
        function outline = roiOutline(~,roi)
            switch string(roi.shape)
                case "rect"
                    half = roi.sizeMM/2;
                    outline = [-half(1),-half(2);half(1),-half(2); ...
                        half(1),half(2);-half(1),half(2);-half(1),-half(2)];
                case "circle"
                    theta = linspace(0,2*pi,181)';
                    outline = roi.sizeMM(1)/2*[cos(theta),sin(theta)];
                case "poly"
                    outline = roi.polyVerticesMM-roi.centerMM;
                    outline(end+1,:) = outline(1,:);
            end
            c = cosd(roi.angleDeg);
            s = sind(roi.angleDeg);
            outline = [c*outline(:,1)-s*outline(:,2), ...
                s*outline(:,1)+c*outline(:,2)]+roi.centerMM;
        end
    end
end
