// Optional editable project export. Requires JDK 21 and Umamo 0.6.0 on the classpath.
import java.nio.file.*;
import java.util.*;
import kotlin.jvm.functions.Function1;
import org.umamo.format.cmo3.*;
import org.umamo.format.cmo3.model.custom.*;
import org.umamo.format.moc3.Moc3;
import org.umamo.format.moc3.moc.MocVersion;
import org.umamo.format.png.PngCodec;
import org.umamo.interop.AtlasPageSet;
import org.umamo.interop.cmo3.export.*;
import org.umamo.interop.moc3.Moc3ExportOptions;
import org.umamo.interop.moc3.export.Moc3Export;
import org.umamo.render.Moc3RestMeshKt;
import org.umamo.runtime.model.*;

public class EditorExport {
    private static final int SIZE = 2048;
    private static final Cmo3 CODEC = Cmo3.INSTANCE;
    private static final PngCodec PNG = PngCodec.INSTANCE;

    // Kotlin's import packages and mangled value-class accessors are not Java identifiers.
    private static Object importer(String type) throws Exception {
        return Class.forName("org.umamo.interop." + type).getField("INSTANCE").get(null);
    }

    private static Object call(Object target, String name, Object... args) throws Exception {
        for (var method : target.getClass().getMethods()) {
            if (method.getParameterCount() == args.length &&
                    (method.getName().equals(name) || method.getName().startsWith(name + "-")))
                return method.invoke(target, args);
        }
        throw new NoSuchMethodException(name);
    }

    private static String id(Object item) throws Exception {
        return (String) call(item, "getId");
    }

    // Kotlin data-class components follow the same order as copy() parameters.
    @SuppressWarnings("unchecked")
    private static <T> T with(T item, int component, Object value) throws Exception {
        var copy = Arrays.stream(item.getClass().getMethods())
                .filter(m -> m.getName().startsWith("copy-") && !m.getName().contains("$"))
                .findFirst().orElseThrow();
        Object[] args = new Object[copy.getParameterCount()];
        for (int i = 0; i < args.length; i++)
            args[i] = i + 1 == component ? value : call(item, "component" + (i + 1));
        return (T) copy.invoke(item, args);
    }

    private static void check(boolean ok, String detail) {
        if (!ok) throw new IllegalStateException(detail);
    }

    private static PuppetModel runtime(byte[] data) throws Exception {
        var doc = Moc3.INSTANCE.read(data);
        var model = (PuppetModel) call(importer("moc3.import.Moc3Import"), "fromMocDocument", doc, null, true);
        return Moc3RestMeshKt.restMeshesToCanvasSpace(model);
    }

    private record Layer(String id, int index, int left, int top, int page, int x, int y, boolean visible) {
        static Layer parse(String line) {
            String[] p = line.split("\\t", -1);
            check(p.length == 8 && p[0].matches("[A-Za-z0-9_-]+") && p[7].matches("[01]"), "Invalid layer row");
            return new Layer(p[0], Integer.parseInt(p[1]), Integer.parseInt(p[2]), Integer.parseInt(p[3]),
                    Integer.parseInt(p[4]), Integer.parseInt(p[5]), Integer.parseInt(p[6]), p[7].equals("1"));
        }

        String key() { return "lyid:" + index; }

        Cmo3SourceLayerWeb.SourceLayerInput input(Path dir, Drawable mesh) throws Exception {
            var image = PNG.read(Files.readAllBytes(dir.resolve("layers").resolve(id + ".png")));
            check(page >= 0 && page == mesh.getTexturePage() && x >= 0 && y >= 0 &&
                    x <= SIZE - image.getWidth() && y <= SIZE - image.getHeight(), "Atlas placement " + id);
            var placement = new AtlasPlacement(page, x, y, 1, 1, 0);
            float[] uv = mesh.getMesh().getUvs().clone();
            for (int i = 0; i < uv.length; i += 2) {
                uv[i] = (uv[i] * SIZE - x) / image.getWidth();
                uv[i + 1] = (uv[i + 1] * SIZE - y) / image.getHeight();
            }
            return new Cmo3SourceLayerWeb.SourceLayerInput(id, id, id, key(), "", visible, left, top,
                    image, placement, List.of(id), Map.of(id, uv));
        }
    }

    private static void export(Path dir, String name, int width, int height, PuppetModel art,
                               Map<String,Layer> rows, Map<String,Drawable> meshes) throws Exception {
        long now = System.currentTimeMillis();
        var blank = Cmo3SkeletonBuilder.INSTANCE.buildBlank$umamo_interop(name, width, height,
                Cmo3TargetVersion.V50.getVersionNo(), null);
        var layers = new ArrayList<Cmo3SourceLayerWeb.SourceLayerInput>();
        var pages = new ArrayList<Cmo3PageImage>();
        var regions = new ArrayList<List<Cmo3ImageChainBuilder.DrawableRegion>>();
        int lastPage = 0;
        for (Layer row : rows.values()) {
            layers.add(row.input(dir, meshes.get(row.id)));
            lastPage = Math.max(lastPage, row.page);
        }
        for (int page = 0; page <= lastPage; page++) {
            byte[] data = Files.readAllBytes(dir.resolve("atlas_" + page + ".png"));
            var image = PNG.read(data);
            check(image.getWidth() == SIZE && image.getHeight() == SIZE, "Invalid atlas size " + page);
            pages.add(new Cmo3PageImage(data, SIZE, SIZE, null));
            regions.add(List.of());
        }
        var source = new Cmo3SourceLayerWeb.SourceImageInput(name + ".psd", name + ".psd", now,
                width, height, layers, null);
        var chain = Cmo3ImageChainBuilder.INSTANCE.populate$umamo_interop(blank.getRoot(), pages,
                regions, now, false, List.of(source));
        var entries = new ArrayList<>(blank.getIconEntries());
        entries.addAll(chain.getPngEntries());
        var project = CODEC.read(Cmo3FreshFile.INSTANCE.assemble$umamo_interop(blank.getRoot(), entries, 0));
        Cmo3Conversion.INSTANCE.rebindImageResources$umamo_interop(chain, project);
        var model = with(art, 10, ParametersKt.materializedParameterTree(art));
        var report = Cmo3Export.INSTANCE.apply(model, project, chain.getBindingByDrawableId(),
                List.of(), tile -> null, now, null);
        report.getNotices().stream().limit(5).forEach(System.err::println);
        CODEC.write(project, dir.resolve(name + ".cmo3").toFile());
    }

    private static AtlasPageSet atlas(Cmo3Model project) throws Exception {
        var api = Class.forName("org.umamo.interop.cmo3.import.Cmo3AtlasPagesKt");
        Function1<CImageResource, byte[]> extract = project::extractLayerPng;
        return (AtlasPageSet) api.getMethod("cmo3AtlasPages", CModelSource.class, Function1.class)
                .invoke(null, project.getRoot(), extract);
    }

    // The editor may merge motion and opacity keys into a single grid on re-import.
    private static Map<String,Set<Float>> bindings(Drawable drawable) throws Exception {
        var result = new TreeMap<String,Set<Float>>();
        var grids = new ArrayList<KeyformGrid<?>>();
        grids.add(drawable.getGeometryGrid());
        grids.addAll(drawable.getChannelGrids().getGridsByChannel().values());
        for (var grid : grids) {
            if (grid == null) continue;
            for (var axis : grid.getAxes()) {
                var name = (String) call(axis, "getParameterId");
                var keys = result.computeIfAbsent(name, ignored -> new TreeSet<>());
                for (float key : axis.getKeys()) keys.add(key);
            }
        }
        return result;
    }

    private static void verify(Path dir, String name, PuppetModel art, Map<String,Layer> rows,
                               Map<String,Drawable> meshes) throws Exception {
        var project = CODEC.read(dir.resolve(name + ".cmo3").toFile());
        var doc = call(importer("cmo3.import.Cmo3Import"), "importModelSource", project.getRoot(), true);
        var saved = (PuppetModel) call(doc, "getPuppet");
        var ingest = call(doc, "getAtlasIngest");
        var tiles = (Map<?,?>) call(ingest, "getTileIdByDrawableId");
        var assets = (Map<?,?>) call(ingest, "getImageResourceByTile");
        var atlas = atlas(project);
        var layers = saved.getSources().getFirst().getLayers();
        check(layers.size() == rows.size() && saved.getDrawables().size() == meshes.size(), "Layer count");
        for (var layer : layers) {
            var row = rows.get(layer.getName());
            check(row != null && layer.getKey().equals(row.key()) && layer.getLeft() == row.left &&
                    layer.getTop() == row.top && layer.getVisible() == row.visible, "Layer metadata " + layer.getName());
            var image = PNG.read(project.extractLayerPng((CImageResource) assets.get(tiles.get(row.id))));
            var ref = PNG.read(Files.readAllBytes(dir.resolve("layers").resolve(row.id + ".png")));
            check(image.getWidth() == ref.getWidth() && image.getHeight() == ref.getHeight() &&
                    Arrays.equals(image.getRgba(), ref.getRgba()), "Layer pixels " + row.id);
        }
        var checked = new HashSet<Integer>();
        var bound = new ArrayList<Drawable>();
        for (var drawable : saved.getDrawables()) {
            String key = id(drawable);
            var ref = meshes.get(key);
            check(bindings(ref).equals(bindings(drawable)), "Editor parameter bindings " + key);
            int page = atlas.getAtlasIndexByDrawableId().get(key);
            if (checked.add(page)) {
                byte[] original = Files.readAllBytes(dir.resolve("atlas_" + ref.getTexturePage() + ".png"));
                check(Arrays.equals(original, atlas.getPageBytes().get(page)), "Atlas bytes " + page);
            }
            var uv = drawable.getMesh().getUvs();
            var expected = ref.getMesh().getUvs();
            check(uv.length == expected.length, "UV count " + key);
            for (int i = 0; i < uv.length; i++)
                check(Math.abs(uv[i] - expected[i]) * SIZE <= 0.01f, "UV mismatch " + key);
            bound.add(with(drawable, 19, ref.getTexturePage()));
        }
        check(saved.getParameters().size() == art.getParameters().size(), "Parameter count");
        // Flat mesh rigs need only SDK 4.0 features for the diagnostic runtime round trip.
        float ppu = Math.max(art.getCanvasWidth(), art.getCanvasHeight());
        var proof = Moc3Export.INSTANCE.write(with(saved, 4, bound), MocVersion.V40,
                new Moc3ExportOptions(true, true, false, true, true, true, ppu));
        proof.getSecond().getNotices().stream().limit(5).forEach(System.err::println);
        var result = runtime(proof.getFirst());
        check(result.getDrawables().size() == rows.size() &&
                result.getParameters().size() == art.getParameters().size(), "Proof counts");
        for (var mesh : result.getDrawables()) {
            String key = id(mesh);
            check(bindings(meshes.get(key)).equals(bindings(mesh)), "Proof parameter bindings " + key);
        }
        Files.write(dir.resolve("proof.moc3"), proof.getFirst());
        System.out.printf("Verified %d layers, %d pages, %d parameters%n", rows.size(), checked.size(),
                saved.getParameters().size());
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "Usage: EditorExport <folder> <name> <canvas-width> <canvas-height>");
        Path dir = Path.of(args[0]);
        String name = args[1];
        check(name.matches("[\\p{L}\\p{N}_ -]+") && !name.equalsIgnoreCase("proof"), "Invalid name");
        int width = Integer.parseInt(args[2]), height = Integer.parseInt(args[3]);
        var art = runtime(Files.readAllBytes(dir.resolve(name + ".moc3")));
        check(art.getDeformers().isEmpty() && width == Math.round(art.getCanvasWidth()) &&
                height == Math.round(art.getCanvasHeight()), "Expected flat meshes and matching canvas dimensions");
        var meshes = new HashMap<String,Drawable>();
        for (var mesh : art.getDrawables()) meshes.put(id(mesh), mesh);
        var rows = new LinkedHashMap<String,Layer>();
        var indices = new HashSet<Integer>();
        for (String line : Files.readAllLines(dir.resolve("layers.tsv"))) {
            var row = Layer.parse(line);
            check(rows.put(row.id, row) == null && indices.add(row.index), "Duplicate layer " + row.id);
        }
        check(!rows.isEmpty() && rows.keySet().equals(meshes.keySet()), "Layer IDs differ from drawable IDs");
        export(dir, name, width, height, art, rows, meshes);
        verify(dir, name, art, rows, meshes);
    }
}
