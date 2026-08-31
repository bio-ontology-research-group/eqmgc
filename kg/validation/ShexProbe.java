// scripts/validation/ShexProbe.java
// Diagnostic: load a ShEx schema with Jena and print every shape's IRI label,
// plus the schema's source URI. Used to compare the IRIs Jena registers
// against the IRIs a shape map expects.
//
// Usage:
//   java --source 21 -cp <jena-shex-jars> ShexProbe.java <shapesPath> [<shapeMapPath>]

import java.util.List;

import org.apache.jena.shex.Shex;
import org.apache.jena.shex.ShexSchema;
import org.apache.jena.shex.ShexShape;
import org.apache.jena.shex.ShapeMap;

public class ShexProbe {
    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            System.out.println("Usage: ShexProbe <shapesPath> [<shapeMapPath>]");
            System.exit(2);
        }
        String shapesPath = args[0];
        System.out.println("=== Probe schema: " + shapesPath + " ===");
        ShexSchema schema = Shex.readSchema(shapesPath);
        System.out.println("Schema source: " + schema.getSource());
        List<ShexShape> shapes = schema.getShapes();
        System.out.println("Shape count: " + shapes.size());
        for (ShexShape s : shapes) {
            System.out.println("  shape label: " + s.getLabel());
        }

        if (args.length >= 2) {
            String shapeMapPath = args[1];
            System.out.println("\n=== Probe shape map: " + shapeMapPath + " ===");
            ShapeMap sm = Shex.readShapeMap(shapeMapPath);
            int n = sm.entries().size();
            System.out.println("Map entry count: " + n);
            int i = 0;
            for (var entry : sm.entries()) {
                if (i++ >= 3) break;
                System.out.println("  entry[" + (i-1) + "]: " + entry);
            }
        }
    }
}
