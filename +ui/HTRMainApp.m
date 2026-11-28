classdef HTRMainApp < handle
    % Programmatic four-tab desktop shell for HTRBench.
    properties
        Figure
        Project
        SelectedIndex = 1
        TabGroup
        CalibrationTab
        ExtractionTab
        AnalysisTab
        CompareTab
        ItemTable
        StatusLabel
        StatusBase = ""
        LayerImage
        LayerMask
        LayerWire
        LayerEndpoints
        LayerCold
        LayerHeat
        LayerDatum
        LayerROI
    end
    methods
        function app = HTRMainApp(varargin)
            visible = "on";
            if mod(numel(varargin),2) ~= 0
                error('HTRBench:InvalidArgument', ...
                    '名前と値を組にして指定してください。');
            end
            for k = 1:2:numel(varargin)
                if string(varargin{k}) == "Visible"
                    visible = string(varargin{k+1});
                else
                    error('HTRBench:InvalidArgument', ...
                        '不明なアプリケーション設定です。');
                end
            end
            app.Project = model.HTRProject();
            app.Figure = uifigure('Name','HTRBench | シートヒーター解析', ...
                'Position',[80,80,1440,880],'Visible','off', ...
                'CloseRequestFcn',@(~,~)app.close());
            root = uigridlayout(app.Figure,[3,1]);
            root.RowHeight = {42,'1x',28};
            root.ColumnWidth = {'1x'};
            root.Padding = [5,5,5,5];
            root.RowSpacing = 5;
            toolbar = uigridlayout(root,[1,6]);
            toolbar.Layout.Row = 1;
            toolbar.ColumnWidth = {100,100,100,170,130,'1x'};
            toolbar.RowHeight = {'1x'};
            toolbar.Padding = [0,0,0,0];
            app.toolbarButton(toolbar,1,'新規',@()app.newProject());
            app.toolbarButton(toolbar,2,'開く .mat',@()app.openProject());
            app.toolbarButton(toolbar,3,'保存 .mat',@()app.saveProject());
            app.toolbarButton(toolbar,4,'デモを読み込む',@()app.loadDemoProject());
            app.toolbarButton(toolbar,5,'レポート出力',@()app.exportReport());
            titleLabel = uilabel(toolbar,'Text','HTRBench  |  R2026a', ...
                'FontWeight','bold','HorizontalAlignment','right');
            titleLabel.Layout.Column = 6;
            workspace = uigridlayout(root,[1,2]);
            workspace.Layout.Row = 2;
            workspace.ColumnWidth = {240,'1x'};
            workspace.RowHeight = {'1x'};
            workspace.Padding = [0,0,0,0];
            sidebar = uipanel(workspace,'Title','HTRプロジェクトとレイヤー');
            sidebar.Layout.Column = 1;
            sideGrid = uigridlayout(sidebar,[12,1]);
            sideGrid.RowHeight = {250,40,40,30,30,30,30,30,30,30,30,'1x'};
            sideGrid.Padding = [6,6,6,6];
            app.ItemTable = uitable(sideGrid,'ColumnName',{'HTR','比較'}, ...
                'ColumnEditable',[false,true], ...
                'CellSelectionCallback',@(~,event)app.guarded(@()app.selectCell(event)), ...
                'CellEditCallback',@(~,event)app.guarded(@()app.editItemTable(event)));
            app.ItemTable.Layout.Row = 1;
            sampleButtons = uigridlayout(sideGrid,[1,2]);
            sampleButtons.Layout.Row = 2;
            sampleButtons.ColumnWidth = {'1x','1x'};
            sampleButtons.RowHeight = {'1x'};
            sampleButtons.Padding = [0,0,0,0];
            uibutton(sampleButtons,'Text','HTRを追加', ...
                'ButtonPushedFcn',@(~,~)app.guarded(@()app.addItem()));
            uibutton(sampleButtons,'Text','複製', ...
                'ButtonPushedFcn',@(~,~)app.guarded(@()app.duplicateItem()));
            editButtons = uigridlayout(sideGrid,[1,2]);
            editButtons.Layout.Row = 3;
            editButtons.ColumnWidth = {'1x','1x'};
            editButtons.RowHeight = {'1x'};
            editButtons.Padding = [0,0,0,0];
            uibutton(editButtons,'Text','名前変更', ...
                'ButtonPushedFcn',@(~,~)app.guarded(@()app.renameItem()));
            uibutton(editButtons,'Text','削除', ...
                'ButtonPushedFcn',@(~,~)app.guarded(@()app.deleteItem()));
            app.LayerImage = uicheckbox(sideGrid,'Text','元画像','Value',true, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()app.refreshAll()));
            app.LayerImage.Layout.Row = 4;
            app.LayerMask = uicheckbox(sideGrid,'Text','抽出マスク','Value',true, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()app.refreshAll()));
            app.LayerMask.Layout.Row = 5;
            app.LayerWire = uicheckbox(sideGrid,'Text','発熱線の中心線','Value',true, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()app.refreshAll()));
            app.LayerWire.Layout.Row = 6;
            app.LayerEndpoints = uicheckbox(sideGrid,'Text','端点・分岐点', ...
                'Value',false, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()app.refreshAll()));
            app.LayerEndpoints.Layout.Row = 7;
            app.LayerCold = uicheckbox(sideGrid,'Text','非発熱リード線','Value',true, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()app.refreshAll()));
            app.LayerCold.Layout.Row = 8;
            app.LayerHeat = uicheckbox(sideGrid,'Text','熱拡散マップ','Value',false, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()app.refreshAll()));
            app.LayerHeat.Layout.Row = 9;
            app.LayerDatum = uicheckbox(sideGrid,'Text','物理基準軸', ...
                'Value',true, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()app.refreshAll()));
            app.LayerDatum.Layout.Row = 10;
            app.LayerROI = uicheckbox(sideGrid,'Text','銅板 ROI','Value',true, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()app.refreshAll()));
            app.LayerROI.Layout.Row = 11;
            app.TabGroup = uitabgroup(workspace);
            app.TabGroup.Layout.Column = 2;
            app.CalibrationTab = ui.TabCalibration(app,app.TabGroup);
            app.ExtractionTab = ui.TabExtraction(app,app.TabGroup);
            app.AnalysisTab = ui.TabAnalysis(app,app.TabGroup);
            app.CompareTab = ui.TabCompare(app,app.TabGroup);
            app.TabGroup.SelectionChangedFcn = ...
                @(~,~)app.guarded(@()app.tabChanged());
            app.StatusLabel = uilabel(root,'Text','準備完了 | HTR未選択');
            app.StatusLabel.Layout.Row = 3;
            app.Figure.WindowButtonMotionFcn = ...
                @(~,~)app.guarded(@()app.mouseMoved());
            app.Figure.WindowKeyPressFcn = ...
                @(~,event)app.guarded(@()app.keyPressed(event));
            app.Figure.WindowScrollWheelFcn = ...
                @(~,event)app.guarded(@()app.scrollWheel(event));
            app.Figure.Visible = visible;
            app.refreshAll();
        end
        function item = currentItem(app)
            item = [];
            if app.SelectedIndex >= 1 && app.SelectedIndex <= numel(app.Project.items)
                item = app.Project.items(app.SelectedIndex);
            end
        end
        function guarded(app, action)
            try
                action();
            catch exception
                if isvalid(app.Figure)
                    uialert(app.Figure,ui.localizeError(exception), ...
                        'HTRBench エラー');
                end
            end
        end
        function varargout = runBusy(app, message, action)
            if strcmp(app.Figure.Visible,'off')
                if nargout > 0
                    [varargout{1:nargout}] = action();
                else
                    action();
                end
                return;
            end
            progress = uiprogressdlg(app.Figure,'Title','HTRBench', ...
                'Message',message,'Indeterminate','on');
            cleanup = onCleanup(@()delete(progress));
            if nargout > 0
                [varargout{1:nargout}] = action();
            else
                action();
            end
        end
        function refreshAll(app)
            items = app.Project.items;
            names = cell(numel(items),1);
            selected = false(numel(items),1);
            for k = 1:numel(items)
                names{k} = char(items(k).name);
                selected(k) = items(k).selectedForCompare;
            end
            app.ItemTable.Data = table(names,selected,'VariableNames',{'HTR','比較'});
            app.CalibrationTab.refresh();
            app.ExtractionTab.refresh();
            app.AnalysisTab.refresh();
            app.CompareTab.refresh();
            item = app.currentItem();
            if isempty(item)
                app.StatusBase = "準備完了 | HTR未選択";
            else
                app.StatusBase = string(sprintf( ...
                    '%s | %.3f mm/px | 発熱線 %.1f mm | 端点 %d | 分岐点 %d', ...
                    item.name,1/item.calibration.pxPerMm, ...
                    item.wireGraph.totalHeatingLengthMM(), ...
                    item.wireGraph.endpointCount,item.wireGraph.branchpointCount));
                if item.wireGraphDirty
                    app.StatusBase = app.StatusBase + " | 配線の再解析待ち";
                end
            end
            app.StatusLabel.Text = char(app.StatusBase);
        end
        function updateMouseStatus(app)
            item = app.currentItem();
            if isempty(item), return; end
            activeTab = app.TabGroup.SelectedTab;
            if activeTab == app.CalibrationTab.Tab
                if strcmp(app.CalibrationTab.DisplayField.Value,'Raw'), return; end
                axisHandle = app.CalibrationTab.Axes;
                pixelCoordinates = true;
            elseif activeTab == app.ExtractionTab.Tab
                axisHandle = app.ExtractionTab.Axes;
                pixelCoordinates = true;
            elseif activeTab == app.AnalysisTab.Tab
                axisHandle = app.AnalysisTab.ImageAxes;
                pixelCoordinates = true;
            else
                axisHandle = app.CompareTab.OverlayAxes;
                pixelCoordinates = false;
            end
            currentPosition = axisHandle.CurrentPoint;
            point = currentPosition(1,1:2);
            limitsX = axisHandle.XLim;
            limitsY = axisHandle.YLim;
            if point(1) < min(limitsX) || point(1) > max(limitsX) || ...
                    point(2) < min(limitsY) || point(2) > max(limitsY)
                app.StatusLabel.Text = char(app.StatusBase);
                return;
            end
            if pixelCoordinates
                point = vision.pxToPhysicalMM(point,item.calibration);
            end
            app.StatusLabel.Text = sprintf('%s | X %.2f, Y %.2f mm', ...
                char(app.StatusBase),point(1),point(2));
        end
        function mouseMoved(app)
            app.updateMouseStatus();
            if app.TabGroup.SelectedTab == app.ExtractionTab.Tab
                app.ExtractionTab.updateCursor();
            end
        end
        function keyPressed(app,event)
            if app.TabGroup.SelectedTab ~= app.ExtractionTab.Tab
                return;
            end
            key = lower(string(event.Key));
            modifiers = string(event.Modifier);
            if any(modifiers == "control") && key == "z"
                app.ExtractionTab.undo();
            elseif any(modifiers == "control") && key == "y"
                app.ExtractionTab.redo();
            elseif key == "1"
                app.ExtractionTab.BrushMode.Value = 'AddWire';
            elseif key == "2"
                app.ExtractionTab.BrushMode.Value = 'MarkNonHeating';
            elseif key == "tab"
                app.LayerMask.Value = ~app.LayerMask.Value;
                app.refreshAll();
            end
        end
        function scrollWheel(app,event)
            if app.TabGroup.SelectedTab == app.ExtractionTab.Tab
                app.ExtractionTab.zoomAtCursor(event.VerticalScrollCount);
            end
        end
        function loadDemoProject(app)
            app.Project = app.runBusy('デモ用 HTR を作成しています', ...
                @()io.createDemoProject());
            app.SelectedIndex = 1;
            app.refreshAll();
        end
        function newProject(app)
            app.Project = model.HTRProject();
            app.SelectedIndex = 1;
            app.refreshAll();
        end
        function openProject(app, path)
            if nargin < 2
                [name,folder] = uigetfile('*.mat','HTRBench プロジェクトを開く');
                if isequal(name,0), return; end
                path = fullfile(folder,name);
            end
            app.Project = app.runBusy('プロジェクトを読み込んでいます',@()io.loadProject(path));
            app.SelectedIndex = 1;
            app.refreshAll();
        end
        function saveProject(app, path)
            if nargin < 2
                [name,folder] = uiputfile('*.mat','HTRBench プロジェクトを保存');
                if isequal(name,0), return; end
                path = fullfile(folder,name);
            end
            app.ensureTopology(app.Project.items);
            app.runBusy('プロジェクトを保存しています',@()io.saveProject(app.Project,path));
        end
        function exportReport(app, folder)
            if nargin < 2
                folder = uigetdir(pwd,'レポートの保存先を選択');
                if isequal(folder,0), return; end
            end
            app.runBusy('比較 CSV と PNG を出力しています', ...
                @()io.exportComparisonReport(app.Project, ...
                physics.compareHTRs(app.Project,20,app.Project.normalizationMode),folder));
        end
        function addItem(app)
            item = model.HTRItem("HTR " + string(numel(app.Project.items)+1));
            app.Project.addItem(item);
            app.SelectedIndex = numel(app.Project.items);
            app.refreshAll();
        end
        function duplicateItem(app)
            source = app.currentItem();
            if isempty(source), return; end
            copy = model.HTRItem(source.name + " copy");
            fields = {'colorRGB','selectedForCompare','rawImage','rawCarrierMask', ...
                'rectifiedImage','carrierMask','carrierSizeMM','wireMask', ...
                'nonHeatingMask','padMask','calibration','wireGraph', ...
                'circuit','thermal','wireGraphDirty'};
            for k = 1:numel(fields), copy.(fields{k}) = source.(fields{k}); end
            app.Project.addItem(copy);
            app.SelectedIndex = numel(app.Project.items);
            app.refreshAll();
        end
        function renameItem(app)
            item = app.currentItem();
            if isempty(item), return; end
            [answer,accepted] = ui.promptText(app.Figure, ...
                'HTR の名前を変更','HTR 名:',item.name);
            if ~accepted, return; end
            item.name = answer;
            app.refreshAll();
        end
        function deleteItem(app)
            if isempty(app.currentItem()), return; end
            app.Project.removeItem(app.SelectedIndex);
            app.SelectedIndex = min(app.SelectedIndex,numel(app.Project.items));
            app.refreshAll();
        end
        function close(app)
            if ~isempty(app.Figure) && isvalid(app.Figure)
                app.Figure.CloseRequestFcn = [];
                delete(app.Figure);
            end
        end
        function tabChanged(app)
            if app.TabGroup.SelectedTab == app.AnalysisTab.Tab
                app.ensureTopology(app.currentItem());
            elseif app.TabGroup.SelectedTab == app.CompareTab.Tab
                app.ensureTopology(app.Project.selectedItems());
            end
            app.refreshAll();
        end
        function ensureTopology(app,items)
            for k = 1:numel(items)
                if items(k).wireGraphDirty
                    app.runBusy('配線トポロジーを解析しています', ...
                        @()items(k).rebuildTopology());
                end
            end
        end
    end
    methods (Access = private)
        function toolbarButton(app,parent,column,label,callback)
            button = uibutton(parent,'Text',label, ...
                'ButtonPushedFcn',@(~,~)app.guarded(callback));
            button.Layout.Column = column;
        end
        function selectCell(app,event)
            if isempty(event.Indices), return; end
            app.SelectedIndex = event.Indices(1,1);
            app.refreshAll();
        end
        function editItemTable(app,event)
            if isempty(event.Indices) || event.Indices(1,2) ~= 2, return; end
            app.Project.items(event.Indices(1,1)).selectedForCompare = ...
                logical(event.NewData);
            app.refreshAll();
        end
    end
end
