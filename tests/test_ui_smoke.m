function tests = test_ui_smoke
tests = functiontests(localfunctions);
end

function testFourTabDemoAndReport(testCase)
app = main_HTRBench('Visible','off');
closeApp = onCleanup(@()app.close());
app.loadDemoProject();
verifyEqual(testCase,numel(app.TabGroup.Children),4);
verifyEqual(testCase,numel(app.Project.items),2);
verifyTrue(testCase,contains(string(app.Figure.Name),"シートヒーター"));
verifyTrue(testCase,contains(string(app.CalibrationTab.Tab.Title),"校正"));
verifyTrue(testCase,contains(string(app.ExtractionTab.Tab.Title),"配線抽出"));
verifyEqual(testCase,string(app.AnalysisTab.ShapeField.ItemsData), ...
    ["rect","circle","poly"]);
verifyTrue(testCase,any(contains( ...
    string(app.CompareTab.SummaryTable.ColumnName),"ROI内線長")));
verifyTrue(testCase,contains(string(app.AnalysisTab.KpiROI.Text),"W"));
verifyFalse(testCase,contains(string(app.AnalysisTab.KpiCopper.Text),"NaN"));
toolboxError = MException('HTRBench:MissingToolbox', ...
    'Deep Learning Toolbox is required.');
verifyTrue(testCase,contains(string(ui.localizeError(toolboxError)), ...
    "Deep Learning Toolbox が必要"));
tabs = {app.CalibrationTab.Tab,app.ExtractionTab.Tab, ...
    app.AnalysisTab.Tab,app.CompareTab.Tab};
for k = 1:numel(tabs)
    app.TabGroup.SelectedTab = tabs{k};
    drawnow;
end

app.AnalysisTab.XField.Value = 7;
app.AnalysisTab.YField.Value = -4;
app.AnalysisTab.numericChanged();
verifyEqual(testCase,app.Project.roi.centerMM,[7,-4]);
app.AnalysisTab.ShapeField.Value = 'circle';
app.AnalysisTab.numericChanged();
verifyEqual(testCase,app.Project.roi.shape,"circle");
app.AnalysisTab.ShapeField.Value = 'rect';
app.AnalysisTab.numericChanged();
position = app.AnalysisTab.ROIHandle.Position;
verifyTrue(testCase,app.AnalysisTab.ROIHandle.Rotatable);
app.AnalysisTab.ROIHandle.Position = position+[4,0,0,0];
app.AnalysisTab.roiMoved(false);
verifyEqual(testCase,app.Project.roi.centerMM,[8,-4],'AbsTol',1e-8);
app.CompareTab.ModeField.Value = 'matched_instant_power';
app.CompareTab.changeMode();
verifyEqual(testCase,app.Project.normalizationMode,"matched_instant_power");
app.CompareTab.ReferencePowerField.Value = 75;
app.CompareTab.changeReference();
verifyEqual(testCase,app.Project.referencePowerW,75);
app.CompareTab.CurveModeField.Value = 'P(t)';
app.CompareTab.refresh();
app.CompareTab.ModeField.Value = 'matched_total_energy';
app.CompareTab.changeMode();
verifyEqual(testCase,app.Project.normalizationMode,"matched_total_energy");
app.LayerHeat.Value = true;
app.LayerEndpoints.Value = true;
app.LayerImage.Value = false;
app.refreshAll();
folder = tempname;
mkdir(folder);
cleanup = onCleanup(@()rmdir(folder,'s'));
app.exportReport(folder);
verifyTrue(testCase,isfile(fullfile(folder,'HTR_comparison.csv')));
verifyTrue(testCase,isfile(fullfile(folder,'P_ROI_vs_T.png')));
verifyTrue(testCase,isfile(fullfile(folder,'HTR_overlay.png')));
end

function testComparisonFormattingAndUncalibratedFields(testCase)
summary = table(["A";"B"],[1;2],[NaN;NaN],[1;1.5], ...
    'VariableNames',{'HTR','L_ROI_mm','Q_Cu_W','P_ROI_W'});
[displayData,labels] = ui.formatComparisonTable(summary,1);
verifyFalse(testCase,any(contains(string(labels),"Q_Cu")));
verifyEqual(testCase,displayData{2,3},'+50.0%');
verifyEqual(testCase,displayData{2,2},'1.50');
verifyEqual(testCase,displayData{2,4},'2.0');
app = main_HTRBench('Visible','off');
closeApp = onCleanup(@()app.close());
app.addItem();
item = app.currentItem();
item.rawImage = uint8(zeros(100,100,3));
app.refreshAll();
verifyEqual(testCase,app.CalibrationTab.WidthField.Value,0);
verifyEqual(testCase,app.CalibrationTab.HeightField.Value,0);
verifyEqual(testCase,string(app.CalibrationTab.RectifyButton.Enable),"off");
end

function testDemoExtractionAndRecalibration(testCase)
app = main_HTRBench('Visible','off');
closeApp = onCleanup(@()app.close());
app.loadDemoProject();
app.ExtractionTab.runClassical();
app.ExtractionTab.buildGraph();
item = app.currentItem();
verifyGreaterThan(testCase,item.wireGraph.totalHeatingLengthMM(),700);
app.CalibrationTab.rectify();
item = app.currentItem();
verifyTrue(testCase,item.calibration.isCalibrated);
verifyEmpty(testCase,item.wireGraph.edges);
end

function testSingleHTRAnalysis(testCase)
app = main_HTRBench('Visible','off');
closeApp = onCleanup(@()app.close());
app.loadDemoProject();
app.Project.removeItem(2);
app.refreshAll();
verifyEqual(testCase,numel(app.Project.items),1);
verifyGreaterThan(testCase,size(app.AnalysisTab.MetricsTable.Data,1),0);
result = physics.compareHTRs(app.Project,20,"rated_20C");
verifyEqual(testCase,height(result.summary),1);
end

function testTwoReferenceScaleUI(testCase)
app = main_HTRBench('Visible','off');
closeApp = onCleanup(@()app.close());
app.loadDemoProject();
item = app.currentItem();
calibration = item.calibration;
calibration.referencePairsPx = [100,100;300,100;100,100;220,260];
item.calibration = calibration;
app.CalibrationTab.Reference1Field.Value = 50;
app.CalibrationTab.Reference2Field.Value = 50;
app.CalibrationTab.autoScale();
item = app.currentItem();
verifyEqual(testCase,item.calibration.method,"scale");
verifyTrue(testCase,item.calibration.isCalibrated);
verifyTrue(testCase,all(isfinite(item.carrierSizeMM)));
verifySize(testCase,item.carrierMask, ...
    [size(item.rectifiedImage,1),size(item.rectifiedImage,2)]);
end

function testEditedMaskRebuildsOnAnalysisAndSave(testCase)
app = main_HTRBench('Visible','off');
closeApp = onCleanup(@()app.close());
app.loadDemoProject();
app.TabGroup.SelectedTab = app.ExtractionTab.Tab;
verifyNotEmpty(testCase,app.Figure.WindowKeyPressFcn);
app.keyPressed(struct('Key','2','Modifier',{{}}));
verifyEqual(testCase,string(app.ExtractionTab.BrushMode.Value), ...
    "MarkNonHeating");
app.keyPressed(struct('Key','1','Modifier',{{}}));
verifyEqual(testCase,string(app.ExtractionTab.BrushMode.Value),"AddWire");
app.ExtractionTab.runClassical();
item = app.currentItem();
verifyTrue(testCase,item.wireGraphDirty);
verifyEmpty(testCase,item.wireGraph.edges);
app.TabGroup.SelectedTab = app.AnalysisTab.Tab;
verifyNotEmpty(testCase,app.TabGroup.SelectionChangedFcn);
app.tabChanged();
verifyFalse(testCase,item.wireGraphDirty);
verifyNotEmpty(testCase,item.wireGraph.edges);
app.TabGroup.SelectedTab = app.ExtractionTab.Tab;
app.ExtractionTab.runClassical();
verifyTrue(testCase,item.wireGraphDirty);
path = [tempname,'.mat'];
cleanup = onCleanup(@()deleteIfPresent(path));
app.saveProject(path);
verifyFalse(testCase,item.wireGraphDirty);
verifyTrue(testCase,isfile(path));
end

function deleteIfPresent(path)
if isfile(path), delete(path); end
end
